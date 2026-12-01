"""Local SyncNet inference on user-verified talking-face shot ROIs; no uploads."""
import argparse, json, math, sys, subprocess, tempfile, hashlib
from pathlib import Path
import numpy as np
import qc
from qc_v02 import atomic

def estimate(v,a,maxlag=10):
    # Compare identical interior samples for each shift; positive means audio later.
    n=min(len(v),len(a)); idx=np.arange(maxlag,n-maxlag)
    if len(idx)<30:raise ValueError('Too few interior embeddings')
    shifts=np.arange(-maxlag,maxlag+1); d=np.array([np.linalg.norm(v[idx]-a[idx+s],axis=1).mean() for s in shifts]);j=int(d.argmin()); others=np.abs(shifts-shifts[j])>1
    confidence=float(np.median(d)-d[j]);margin=float(np.min(d[others])-d[j]) if others.any() else 0.
    return {'lag_model_frames':int(shifts[j]),'offset_ms':int(shifts[j])*40,'distance':float(d[j]),'confidence_raw':confidence,'alternative_margin':margin,'boundary':j in (0,len(d)-1),'distance_curve':d.tolist()}

def drift(rows):
    from scipy.stats import theilslopes
    # Nonoverlapping windows from same continuous verified shot only.
    good=[r for r in rows if r.get('quality')=='candidate' and 'offset_ms' in r]; good.sort(key=lambda r:r['start_s']); selected=[]
    for r in good:
      if not selected or r['start_s']>=selected[-1]['end_s']-1e-6:selected.append(r)
    if len(selected)<4:return None
    t=np.array([(r['start_s']+r['end_s'])/2 for r in selected]);y=np.array([r['offset_ms'] for r in selected]);s,inter,lo,hi=theilslopes(y,t)
    return {'slope_ms_per_s':float(s),'slope_interval_95':[float(lo),float(hi)],'span_s':float(t[-1]-t[0]),'windows':len(t),'candidate':bool((lo>0 or hi<0) and abs(s)*(t[-1]-t[0])>=80),'not_proof':True}

def decode(path,start,duration,roi,stream):
    x,y,w,h=roi
    cmd=['ffmpeg','-v','error','-nostdin','-ss',str(start),'-i',str(path),'-t',str(duration)]
    def run(args):return subprocess.run(cmd+args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
    raw=run(['-map','0:v:0','-an','-vf',f'crop={w}:{h}:{x}:{y},fps=25,scale=224:224','-threads','1','-pix_fmt','bgr24','-f','rawvideo','pipe:1']);v=np.frombuffer(raw,np.uint8).reshape(-1,224,224,3)
    audio=np.frombuffer(run(['-map',f'0:a:{stream}','-vn','-ac','1','-ar','16000','-f','s16le','pipe:1']),'<i2')
    return v,audio

class Model:
    def __init__(self,repo,weights,device,batch):
      import torch
      sys.path.insert(0,str(Path(repo).resolve()));from SyncNetModel import S
      self.torch=torch; self.device=('cuda' if torch.cuda.is_available() else 'cpu') if device=='auto' else device;self.batch=batch
      if self.device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA requested but unavailable')
      self.net=S(num_layers_in_fc_layers=1024).to(self.device).eval();state=torch.load(str(weights),map_location='cpu',weights_only=True);self.net.load_state_dict(state,strict=True)
    def features(self,v,a):
      from python_speech_features import mfcc
      t=self.torch; m=mfcc(a,16000).T; n=min(len(v)-4,(m.shape[1]-20)//4+1,len(a)//640-4);vs=[];as_=[]
      if n<1:raise ValueError('not enough data')
      with t.inference_mode():
        for i in range(0,n,self.batch):
          ix=range(i,min(n,i+self.batch)); vv=np.stack([v[j:j+5].transpose(3,0,1,2) for j in ix]);aa=np.stack([m[:,j*4:j*4+20][None] for j in ix]);vs.append(self.net.forward_lip(t.from_numpy(vv).float().to(self.device)).cpu().numpy());as_.append(self.net.forward_aud(t.from_numpy(aa).float().to(self.device)).cpu().numpy())
      return np.concatenate(vs),np.concatenate(as_)

def main():
    p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('--shots',required=True);p.add_argument('--repo',required=True);p.add_argument('--weights',required=True);p.add_argument('--output',required=True);p.add_argument('--audio-stream',type=int,default=0);p.add_argument('--device',choices=['auto','cpu','cuda'],default='auto');p.add_argument('--batch',type=int,default=16);p.add_argument('--window',type=float,default=4);p.add_argument('--step',type=float,default=4);p.add_argument('--min-confidence',type=float,default=3);p.add_argument('--min-margin',type=float,default=.3);a=p.parse_args()
    if a.window<3 or a.step<=0 or a.batch<1 or a.audio_stream<0: p.error('invalid window/step/batch/stream')
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():raise ValueError('Output exists')
    src=Path(a.input).resolve();meta=qc.probe(src);video=next(s for s in meta['streams'] if s['codec_type']=='video');audio=[s for s in meta['streams'] if s['codec_type']=='audio'][a.audio_stream];origins=[float(s['start_time']) for s in (video,audio)];fmt=float(meta['format']['start_time'])
    if max(origins+[fmt])-min(origins+[fmt])>.001:raise ValueError('Unequal stream PTS origins: explicit conform/reference required; no silent normalization')
    shots=json.loads(Path(a.shots).read_text());fps=qc.rate(video.get('avg_frame_rate'));net=Model(a.repo,a.weights,a.device,a.batch);report={'method':'SyncNet learned audiovisual embeddings; 25fps grid; positive=audio late. Uncalibrated confidence; never automatic correction.','device':net.device,'source_sha256':qc.filehash(src),'weights_sha256':qc.filehash(Path(a.weights)),'model_code_sha256':qc.filehash(Path(a.repo)/'SyncNetModel.py'),'source_fps_nominal':fps,'window_s':a.window,'step_s':a.step,'thresholds':{'min_confidence':a.min_confidence,'min_margin':a.min_margin},'coverage':'Only manually verified shots/ROIs. Unlisted scenes not verified; no speaker identity inference.','shots':[]}
    for shot in shots:
      start,end=float(shot['start_s']),float(shot['end_s']);roi=shot['roi'];x,y,w,h=roi
      if not (0<=start<end<=float(meta['format']['duration'])+.001 and x>=0 and y>=0 and w>=32 and h>=32 and x+w<=video['width'] and y+h<=video['height'] and w%2==0 and h%2==0 and x%2==0 and y%2==0):raise ValueError('invalid shot or even-pixel crop')
      rows=[]
      if shot.get('verified_visible_speaker') is True:
       starts=list(np.arange(start,end-a.window+1e-7,a.step));
       if end-start>=3 and (not starts or starts[-1]+a.window<end-.1):starts.append(max(start,end-a.window))
       for t in sorted(set(starts)):
        dur=min(a.window,end-t);row={'start_s':float(t),'end_s':float(t+dur)}
        try:
          v,pcm=decode(src,t,dur,roi,a.audio_stream)
          if abs(len(v)/25-len(pcm)/16000)>.08 or len(v)<70 or np.std(pcm.astype(float))<100:raise ValueError('insufficient audio/video or silence')
          if np.mean(np.abs(np.diff(v[::2].astype(np.int16),axis=0)))<.5:raise ValueError('static face crop')
          vf,af=net.features(v,pcm);m=estimate(vf,af);row.update(m);row['offset_source_frames_estimate']=m['offset_ms']*fps/1000 if fps else None;row['quality']='candidate' if m['confidence_raw']>=a.min_confidence and m['alternative_margin']>=a.min_margin and not m['boundary'] else 'inconclusive'
        except Exception as e:row.update(quality='unavailable',reason=str(e))
        rows.append(row)
      report['shots'].append({'shot':shot,'windows':rows,'drift':drift(rows),'unverified_reason':None if rows else 'No qualifying window or verified visible speaker'})
    if qc.filehash(src)!=report['source_sha256']:raise RuntimeError('source changed')
    atomic(out,report);print(out)
if __name__=='__main__':main()
