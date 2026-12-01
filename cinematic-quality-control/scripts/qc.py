#!/usr/bin/env python3
"""Read-only export QC. Python 3.10+, NumPy, FFmpeg/FFprobe on PATH."""
import argparse, csv, hashlib, html, json, math, os, re, shutil, subprocess, sys, tempfile
from fractions import Fraction
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]

def run(args):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    if p.returncode: raise RuntimeError(f'{args[0]} exit {p.returncode}: {p.stderr.decode(errors="replace")[-2000:]}')
    return p.stdout.decode(errors='replace')

def probe(path, frames=False):
    a=['ffprobe','-v','error','-of','json']
    a+=['-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time,pkt_duration_time,duration_time'] if frames else ['-show_format','-show_streams']
    return json.loads(run(a+[str(path)]))

def readn(stream,n):
    b=bytearray()
    while len(b)<n:
        part=stream.read(n-len(b))
        if not part: break
        b.extend(part)
    return bytes(b)

def runs(indices):
    if not indices:return
    a=b=indices[0]
    for i in indices[1:]:
        if i!=b+1:yield a,b;a=i
        b=i
    yield a,b

def rate(s):
    try:return float(Fraction(s))
    except (ValueError,ZeroDivisionError,TypeError):return None

def filehash(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''): h.update(b)
    return h.hexdigest()

def issue(r,cat,start,end,desc,evidence,confidence='Media',severity='P2',frame_start=None,frame_end=None,track=None,fix=None):
    r['issues'].append(dict(id=f'QC-{len(r["issues"])+1:05d}',category=cat,start_s=start,end_s_exclusive=end,frame_start=frame_start,frame_end_inclusive=frame_end,clip=None,track=track,description=desc,severity=severity,confidence=confidence,evidence=evidence,possible_cause=None,recommended_fix=fix or 'Verificare il segmento e confrontare con timeline e sorgenti.',verification='Riprodurre a velocità normale e ispezionare i fotogrammi/campioni indicati.',status='Da approfondire'))

def coverage(r,name,status,detail):r['coverage'][name]={'status':status,'detail':detail}

def scan_video(path,r,c):
    fs=probe(path,True).get('frames',[])
    pts=[float(f['best_effort_timestamp_time']) if 'best_effort_timestamp_time' in f else None for f in fs]
    origin=pts[0] if pts else None
    pts=[x-origin if x is not None and origin is not None else None for x in pts]
    v=next(s for s in r['metadata']['streams'] if s['codec_type']=='video')
    fps=rate(v.get('avg_frame_rate')); w,h=c['proxy_width'],c['proxy_height']; n=w*h
    def ts(i):return pts[i] if 0<=i<len(pts) else None
    def end(i):
        if i+1<len(pts):return ts(i+1)
        d=fs[i].get('duration_time',fs[i].get('pkt_duration_time')) if i<len(fs) else None
        return ts(i)+float(d) if ts(i) is not None and d else (ts(i)+1/fps if ts(i) is not None and fps else None)
    def add(cat,a,b,desc,ev,conf='Media',sev='P2'):
        issue(r,cat,ts(a),end(b),desc,ev,conf,sev,a,b,'v:0')
    black=[]; near=[]; blur=[]; cuts=[]; flashes=[]; hashes=[]; prev=prev2=None; prev_delta=None; i=0
    # Native frame checksums in showinfo, plus all-frame low-resolution luma features.
    # blackframe operates on native luma; showinfo checksum is not a cryptographic hash.
    filt=f'blackframe=amount={c["black_fraction_min"]*100:.6g}:threshold={c["black_luma_max"]},showinfo,scale={w}:{h}:flags=area,format=gray'
    with tempfile.TemporaryFile() as log:
        p=subprocess.Popen(['ffmpeg','-hide_banner','-nostdin','-v','info','-i',str(path),'-map','0:v:0','-an','-sn','-dn','-vf',filt,'-fps_mode','passthrough','-threads','1','-f','rawvideo','-pix_fmt','gray','pipe:1'],stdout=subprocess.PIPE,stderr=log)
        try:
            while True:
                b=readn(p.stdout,n)
                if not b:break
                if len(b)!=n:raise RuntimeError('Frame proxy troncato')
                x=np.frombuffer(b,dtype=np.uint8).reshape(h,w).astype(np.int16)
                d=float(np.mean(np.abs(x-prev))) if prev is not None else None
                if d is not None and d>=c['scene_delta']:cuts.append(i)
                if d is not None and d<=c['near_freeze_delta']:near.append(i)
                if prev2 is not None and d>=c['scene_delta'] and prev_delta>=c['scene_delta'] and float(np.mean(np.abs(x-prev2)))<=c['flash_neighbor_delta']:flashes.append(i-1)
                lap=4*x[1:-1,1:-1]-x[:-2,1:-1]-x[2:,1:-1]-x[1:-1,:-2]-x[1:-1,2:]
                if float(np.var(lap))<c['blur_laplacian_variance']:blur.append(i)
                prev2,prev,prev_delta=prev,x,d;i+=1
            code=p.wait()
        finally:
            if p.poll() is None:p.kill();p.wait()
            p.stdout.close()
        log.seek(0)
        for line in log:
            s=line.decode(errors='replace')
            if 'Parsed_blackframe' in s:
                m=re.search(r'frame:(\d+)\s+pblack:(\d+)',s)
                if m:black.append(int(m.group(1)))
            if 'Parsed_showinfo' in s:
                m=re.search(r'\bn:\s*(\d+).*?\bchecksum:([0-9A-Fa-f]+)',s)
                if m:hashes.append([int(m.group(1)),m.group(2)])
        if code:raise RuntimeError(f'FFmpeg video exit {code}; copertura incompleta')
    aligned=i==len(pts) and all(t is not None for t in pts) and all(b>a for a,b in zip(pts,pts[1:]))
    if not aligned:
        pts[:]=[None]*i # no fabricated mapping
    for a,b in runs(sorted(set(black))):add('black_frame',a,b,'Fotogrammi quasi neri; intenzionalità da verificare',f'blackframe nativo, soglia Y={c["black_luma_max"]}, frazione >= {c["black_fraction_min"]}','Alta')
    for j in flashes:add('flash_frame',j,j,'Possibile flash frame isolato','Due forti discontinuità consecutive e vicini simili nel proxy')
    exact=[j for (k,a),(j,b) in zip(hashes,hashes[1:]) if j==k+1 and a==b]
    for a,b in runs(exact):add('freeze' if b-a+2>=c['freeze_min_frames'] else 'duplicate_frame',a-1,b,'Sequenza con checksum consecutivi identici; verificare intenzionalità','Checksum showinfo nativo identico','Alta')
    for a,b in runs(near):
        if b-a+2>=c['freeze_min_frames'] and not all(j in exact for j in range(a,b+1)):add('near_freeze',a-1,b,'Movimento molto ridotto nel proxy','Differenza luma media sotto soglia')
    for a,b in runs(blur):
        if b-a+1>=c['blur_min_frames']:add('low_detail',a,b,'Dettaglio ridotto: possibile fuori fuoco, sfondo uniforme o scelta fotografica','Varianza laplaciano su proxy','Bassa','P3')
    # retain compact scene index and checksums for comparative workflow
    r['video']={'decoded_frames':i,'probe_frames':len(fs),'timestamp_mapping_valid':aligned,'first_video_pts_s':origin,'scene_candidates':[{'frame':j,'time_s':ts(j)} for j in cuts],'frame_checksums':[[j,ts(j),h] for j,h in hashes],'proxy_dimensions':[w,h]}
    coverage(r,'video_frames','completo' if aligned else 'parziale',f'{i} frame decodificati; timestamp relativi al primo frame video; proxy per flash, blur e movimento; nero/checksum nativi; non equivale a revisione visiva completa.')
    if aligned and len(pts)>2:
        delta=np.diff(pts); med=float(np.median(delta)); tol=max(0.001,med*0.05)
        for j in np.flatnonzero(delta>1.5*med):add('timestamp_gap',int(j),int(j+1),'Intervallo PTS superiore alla cadenza mediana; può essere VFR',f'delta={delta[j]:.6f}s, mediana={med:.6f}s')
        r['video']['pts_interval_range_s']=[float(delta.min()),float(delta.max())];r['video']['variable_pts_intervals']=bool(np.any(np.abs(delta-med)>tol))

def scan_audio(path,r,c):
    streams=[s for s in r['metadata']['streams'] if s['codec_type']=='audio']; r['audio']=[]
    if not streams:
        issue(r,'missing_audio_stream',None,None,'Nessuna traccia audio presente','FFprobe','Confermato','P1');coverage(r,'audio','completo','Assenza di tracce audio; intenzionalità da verificare.');return
    ok=0
    for s in streams:
        idx=s['index']; sr=int(s['sample_rate']); ch=int(s['channels']); block=max(1,int(sr*c['audio_block_seconds'])); count=0; loud=[]; sil=[]; peak=[]; maxpeak=0.; energy=0.; per_ch=np.zeros(ch); cross=0.; corr=None
        # Native decoded audio, without resampling or channel mixing.
        with tempfile.TemporaryFile() as log:
            p=subprocess.Popen(['ffmpeg','-hide_banner','-nostdin','-v','error','-i',str(path),'-map',f'0:{idx}','-vn','-sn','-dn','-c:a','pcm_f32le','-f','f32le','pipe:1'],stdout=subprocess.PIPE,stderr=log)
            try:
                while True:
                    b=readn(p.stdout,block*ch*4)
                    if not b:break
                    if len(b)%(ch*4):raise RuntimeError('PCM troncato')
                    x=np.frombuffer(b,dtype='<f4').reshape(-1,ch).astype(np.float64); k=len(x); ab=np.abs(x); m=float(ab.max());maxpeak=max(maxpeak,m); en=(x*x).sum(axis=0);energy+=float(en.sum());per_ch+=en
                    if ch==2:cross+=float((x[:,0]*x[:,1]).sum())
                    if m<=10**(c['silence_db']/20):sil.append((count,count+k))
                    if np.any((ab>=c['peak_threshold']).sum(axis=0)>=c['peak_min_samples']):peak.append((count,count+k))
                    count+=k
                code=p.wait()
            finally:
                if p.poll() is None:p.kill();p.wait()
                p.stdout.close()
            if code:raise RuntimeError(f'FFmpeg audio {idx} exit {code}')
        def merge(spans):
            for a,b in spans:
                if a==getattr(merge,'end',None):merge.end=b
                else:
                    if getattr(merge,'start',None) is not None:yield merge.start,merge.end
                    merge.start,merge.end=a,b
            if getattr(merge,'start',None) is not None:yield merge.start,merge.end
            merge.start=merge.end=None
        # All timestamps here are relative to the first decoded audio sample, not the video.
        for a,b in merge(sil):
            if (b-a)/sr>=c['silence_min_seconds']:issue(r,'silence',a/sr,b/sr,'Silenzio o livello molto basso: verificare intenzionalità',f'Picco dei blocchi <= {c["silence_db"]} dBFS','Alta','P2',track=f'audio stream {idx}')
        for a,b in merge(peak):issue(r,'near_full_scale',a/sr,b/sr,'Campioni prossimi a fondo scala: possibile clipping, non dimostrato',f'>= {c["peak_min_samples"]} campioni in almeno un canale per blocco, soglia {c["peak_threshold"]}','Media','P2',track=f'audio stream {idx}')
        if ch==2 and all(per_ch>0):corr=float(cross/math.sqrt(float(per_ch[0]*per_ch[1])))
        rms=math.sqrt(energy/(count*ch)) if count else 0
        stats={'stream_index':idx,'sample_rate':sr,'channels':ch,'sample_frames':count,'duration_s':count/sr,'first_stream_pts_s':s.get('start_time'),'sample_peak_dbfs':20*math.log10(maxpeak) if maxpeak>0 else None,'rms_dbfs':20*math.log10(rms) if rms>0 else None,'stereo_zero_lag_correlation':corr,'timestamp_basis':'relative to first decoded sample; verify stream start and edit lists before timeline mapping'}
        p=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','info','-i',str(path),'-map',f'0:{idx}','-vn','-af','ebur128=peak=true','-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        log=p.stderr.decode(errors='replace'); summary=log.rsplit('Summary:',1)[-1] if 'Summary:' in log else ''
        for key,pattern in [('integrated_lufs',r'\bI:\s*([-+\d.]+)\s*LUFS'),('lra_lu',r'\bLRA:\s*([-+\d.]+)\s*LU'),('true_peak_dbtp',r'Peak:\s*([-+\d.]+)\s*dBFS')]:
            m=re.search(pattern,summary);stats[key]=float(m.group(1)) if p.returncode==0 and m else None
        stats['loudness_measurement']='FFmpeg ebur128; no destination target applied' if p.returncode==0 and summary else 'unavailable'
        r['audio'].append(stats);ok+=1
    coverage(r,'audio','completo' if ok==len(streams) else 'parziale','Tutte le tracce decodificate; livelli, silenzi e near-full-scale; non include intelligibilità, click/pop, room tone o ascolto percettivo.')

def write_reports(r,out):
    out.mkdir(parents=True,exist_ok=True)
    (out/'report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    rows=r['issues']; fields=['id','category','start_s','end_s_exclusive','frame_start','frame_end_inclusive','clip','track','description','severity','confidence','evidence','possible_cause','recommended_fix','verification','status']
    with (out/'issues.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    def e(v):return html.escape('' if v is None else str(v))
    h='<!doctype html><html lang="it"><meta charset="utf-8"><title>Cinematic QC</title><style>body{font:15px system-ui;margin:32px;color:#192637}table{border-collapse:collapse;width:100%;margin-bottom:20px}td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}th{background:#e8eef5}small{color:#555} @media print{body{margin:12px} tr{break-inside:avoid}}</style><h1>Cinematic Quality Control</h1>'
    h+=f'<p><b>{e(r.get("source"))}</b></p><p>{e(r.get("verdict"))}</p><p>Tempo relativo per singolo stream. End esclusivo; frame zero-based. Nessuna certificazione automatica.</p><h2>Copertura</h2><table><tr><th>Controllo</th><th>Stato</th><th>Dettaglio</th></tr>'
    for k,v in r['coverage'].items():h+=f'<tr><td>{e(k)}</td><td>{e(v["status"])}</td><td>{e(v["detail"])}</td></tr>'
    h+='</table><h2>Anomalie e candidati</h2><table><tr>'+''.join(f'<th>{e(k)}</th>' for k in ['ID','Categoria','Inizio s','Fine s','Frame','Traccia','Problema','Gravità','Affidabilità','Evidenza','Verifica'])+'</tr>'
    for x in rows:h+='<tr>'+''.join(f'<td>{e(v)}</td>' for v in [x['id'],x['category'],x['start_s'],x['end_s_exclusive'],f'{x["frame_start"]}–{x["frame_end_inclusive"]}',x['track'],x['description'],x['severity'],x['confidence'],x['evidence'],x['verification']])+'</tr>'
    h+='</table><p>Metadati completi, valori audio e checksum: report.json. Per PDF: stampa questo report in PDF dal browser.</p></html>'
    (out/'report.html').write_text(h,encoding='utf-8')

def analyze(a):
    path=Path(a.input).resolve();out=Path(a.output).resolve();c=json.loads(Path(a.config).read_text(encoding='utf-8'))
    if not path.is_file():raise ValueError('Input non trovato')
    if out.exists() and any((out/n).exists() for n in ('report.json','issues.csv','report.html')):raise ValueError('Report già presente: scegliere nuova directory')
    r={'schema_version':1,'source':str(path),'sha256':filehash(path),'config':c,'metadata':probe(path),'issues':[],'coverage':{},'time_basis':'per-stream relative; timeline mapping not assumed','mode':a.mode}
    for k in ('lip_sync','narrative_continuity','vfx','color_intent','typography','perceptual_audio','timeline_mapping','delivery_specification'):
        coverage(r,k,'non verificabile','Richiede revisione contestuale, specifiche, sorgenti o strumenti specialistici; non eseguito dal motore automatico.')
    if a.spec:
        spec=json.loads(Path(a.spec).read_text(encoding='utf-8')); actual={};v=next((s for s in r['metadata']['streams'] if s['codec_type']=='video'),{});actual.update({k:v.get(k) for k in ('width','height','codec_name','pix_fmt','color_space','color_transfer','color_primaries')}); actual['avg_frame_rate']=v.get('avg_frame_rate');actual['audio_stream_count']=sum(s['codec_type']=='audio' for s in r['metadata']['streams']);actual['format_name']=r['metadata'].get('format',{}).get('format_name')
        for k,expected in spec.items():
            if k not in actual or actual[k] is None:issue(r,'delivery_unknown',None,None,f'Specifica non misurabile: {k}',f'Atteso {expected}','Non verificabile','P1')
            elif (rate(actual[k])!=rate(str(expected)) if k=='avg_frame_rate' else actual[k]!=expected):issue(r,'delivery_mismatch',None,None,f'Specifica non rispettata: {k}',f'Atteso {expected}; effettivo {actual[k]}','Confermato','P1')
        coverage(r,'delivery_specification','parziale','Confronto delle sole chiavi supportate; controlli soggettivi e specifiche non fornite esclusi.')
    for name,fn in [('video_frames',scan_video),('audio',scan_audio)]:
        try:fn(path,r,c)
        except Exception as exc:coverage(r,name,'parziale',str(exc));issue(r,'analysis_failure',None,None,f'Controllo {name} incompleto',str(exc),'Confermato','P1')
    # independent full decode with error handling, all audio/video streams
    p=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v?','-map','0:a?','-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    if p.returncode or p.stderr.strip():issue(r,'decode_error',None,None,'Errori durante la decodifica',p.stderr.decode(errors='replace')[-4000:],'Alta','P0')
    coverage(r,'decode_integrity','completo' if not p.returncode and not p.stderr.strip() else 'parziale','Decodifica FFmpeg di tutte le tracce audio/video; non include validazione semantica.')
    r['verdict']='Richiede verifica/correzione' if any(x['confidence']=='Confermato' and x['severity'] in ('P0','P1') and x['category']!='analysis_failure' for x in r['issues']) else 'Non completamente verificabile — revisione umana e specialistica necessaria'
    write_reports(r,out);print(out/'report.json')
    return r

def compare(a):
    A=json.loads(Path(a.first).read_text(encoding='utf-8'));B=json.loads(Path(a.second).read_text(encoding='utf-8'));out=Path(a.output).resolve()
    if out.exists() and any((out/n).exists() for n in ('report.json','issues.csv','report.html')):raise ValueError('Report già presente')
    r={'source':f'{A["source"]} vs {B["source"]}','issues':[],'coverage':{},'verdict':'Confronto tecnico parziale, non prova di regressione','metadata':{},'mode':'comparative'}
    x=A.get('video',{}).get('frame_checksums',[]);y=B.get('video',{}).get('frame_checksums',[])
    aligned=bool(x and y and len(x)==len(y) and A.get('video',{}).get('timestamp_mapping_valid') and B.get('video',{}).get('timestamp_mapping_valid') and all(i==j and abs(t-u)<1e-5 for (i,t,_),(j,u,_) in zip(x,y)))
    if aligned:
        diff=[i for (i,t,h),(j,u,k) in zip(x,y) if h!=k]
        for a0,b in runs(diff):issue(r,'comparative_pixel_difference',x[a0][1],x[b+1][1] if b+1<len(x) else None,'Checksum decodificati diversi; può essere revisione, codec o color',f'{b-a0+1} frame a pari indice/PTS','Alta','P3',a0,b)
    else:issue(r,'comparison_unaligned',None,None,'Versioni non allineabili automaticamente per indice e PTS','Richiede allineamento per contenuto o timeline','Non verificabile','P2')
    r['comparison']={'sha256_equal':A.get('sha256')==B.get('sha256'),'frame_counts':[len(x),len(y)],'aligned_index_pts':aligned,'issue_counts':[len(A['issues']),len(B['issues'])],'audio_stats_a':A.get('audio',[]),'audio_stats_b':B.get('audio',[])}
    coverage(r,'comparative','parziale','Confronto checksum per indice/PTS; senza allineamento editoriale né confronto lip-sync.');write_reports(r,out);print(out/'report.json')

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
    s=sub.add_parser('scan');s.add_argument('input');s.add_argument('--output',required=True);s.add_argument('--config',default=str(ROOT/'config/default.json'));s.add_argument('--mode',choices=['export','final'],default='export');s.add_argument('--spec')
    s=sub.add_parser('compare');s.add_argument('first');s.add_argument('second');s.add_argument('--output',required=True)
    s=sub.add_parser('doctor')
    a=p.parse_args()
    if a.command=='doctor':print(json.dumps({'python':sys.version,'numpy':np.__version__,'ffmpeg':shutil.which('ffmpeg'),'ffprobe':shutil.which('ffprobe')},indent=2));return 0 if all(shutil.which(x) for x in ('ffmpeg','ffprobe')) else 1
    if a.command=='scan':analyze(a)
    else:compare(a)
    return 0
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print(f'QC error: {e}',file=sys.stderr);sys.exit(2)
