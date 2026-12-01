#!/usr/bin/env python3
"""Reference audio alignment; NOT lip-sync. Positive lag = target later than reference."""
import argparse,json,subprocess,sys
from pathlib import Path
import numpy as np
from scipy.signal import correlate

def decode(path,stream,start,duration,sr):
 p=subprocess.run(['ffmpeg','-v','error','-nostdin','-ss',str(start),'-i',str(path),'-map',f'0:a:{stream}','-t',str(duration),'-vn','-ac','1','-ar',str(sr),'-f','f32le','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
 return np.frombuffer(p.stdout,dtype='<f4').astype(np.float64)

def lag(ref,target,center,maxlag):
 if len(ref)<10 or len(target)<len(ref):return None
 ref=ref-ref.mean(); norm=np.linalg.norm(ref)
 if norm<1e-5:return None
 n=len(ref); c=correlate(target,ref,mode='valid',method='fft'); cs=np.r_[0,np.cumsum(target)];ss=np.r_[0,np.cumsum(target*target)];var=np.maximum(ss[n:]-ss[:-n]-(cs[n:]-cs[:-n])**2/n,0)
 scores=np.divide(c,norm*np.sqrt(var),out=np.zeros_like(c),where=var>1e-10)
 lo=max(0,center-maxlag);hi=min(len(scores),center+maxlag+1)
 if hi<=lo:return None
 valid=np.abs(scores[lo:hi]); j=int(np.argmax(valid))+lo; peak=float(abs(scores[j])); guard=32; mask=np.ones(len(valid),dtype=bool);mask[max(0,j-lo-guard):min(len(mask),j-lo+guard+1)]=False;second=float(valid[mask].max()) if mask.any() else 0.
 return {'lag_samples':j-center,'correlation':float(scores[j]),'alternative_peak':second,'confidence':'Alta' if peak>=.85 and peak-second>=.10 else 'Media' if peak>=.65 and peak-second>=.05 else 'Bassa'}

def main():
 p=argparse.ArgumentParser();p.add_argument('reference');p.add_argument('target');p.add_argument('--ref-stream',type=int,default=0);p.add_argument('--target-stream',type=int,default=0);p.add_argument('--start',type=float,default=1);p.add_argument('--end',type=float,required=True);p.add_argument('--window',type=float,default=4);p.add_argument('--step',type=float,default=10);p.add_argument('--max-lag',type=float,default=.5);p.add_argument('--fps',type=float);p.add_argument('--output',required=True);a=p.parse_args()
 if a.start<a.max_lag or min(a.window,a.step,a.max_lag)<=0 or a.end<a.start+a.window: p.error('Richiesti start >= max-lag, finestra e passo positivi, end >= start+window')
 sr=16000; pad=round(sr*a.max_lag); results=[]
 for t in np.arange(a.start,a.end-a.window+1e-8,a.step):
  ref=decode(a.reference,a.ref_stream,t,a.window,sr);tar=decode(a.target,a.target_stream,t-a.max_lag,a.window+2*a.max_lag,sr);v=lag(ref,tar,pad,pad)
  if v is not None:
   v['offset_ms']=v['lag_samples']*1000/sr;v['offset_frames']=v['lag_samples']*a.fps/sr if a.fps else None
  results.append({'window_start_s':float(t),'window_end_s':float(t+a.window),'result':v})
 good=[(r['window_start_s'],r['result']['offset_ms']) for r in results if r['result'] and r['result']['confidence']=='Alta']; slope=float(np.polyfit(*zip(*good),1)[0]) if len(good)>=3 else None
 data={'method':'Normalized reference-audio correlation, mono 16 kHz. Positive = target delayed. Not lip-sync. Assumes matching recordings and comparable stream timelines; verify edit lists and PTS independently. Low confidence or silence: no corrections.','windows':results,'high_confidence_slope_ms_per_s':slope,'coverage':'sampled windows only','fps_assumed':a.fps}
 with Path(a.output).open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,ensure_ascii=False)
if __name__=='__main__':main()
