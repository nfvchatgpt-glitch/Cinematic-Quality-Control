"""All-frame proxy diagnostics. Candidates, never artistic verdicts."""
import cv2, numpy as np, subprocess, tempfile, json, sqlite3, hashlib
from pathlib import Path
import qc

def measure(a,b,c):
    g=lambda x:cv2.cvtColor(x,cv2.COLOR_BGR2GRAY)
    y=g(b); lab=cv2.cvtColor(b,cv2.COLOR_BGR2LAB); h,w=y.shape
    edge=float(cv2.Laplacian(y,cv2.CV_32F).var()); contrast=float(y.std())
    m={'luma':float(y.mean()),'lab':np.median(lab.reshape(-1,3),axis=0).tolist(),'detail':edge,'contrast':contrast,'cut':False,'motion':None,'dx':None,'dy':None,'local':None,'roi':None,'match':None,'local_flow':None,'clipped':float(np.mean((y<=3)|(y>=252)))}
    if a is None:return m
    p=g(a); delta=float(np.mean(cv2.absdiff(p,y))); hist=lambda x:cv2.calcHist([x],[0],None,[32],[0,256])
    ha,hb=hist(p),hist(y);cv2.normalize(ha,ha,alpha=1,norm_type=cv2.NORM_L1);cv2.normalize(hb,hb,alpha=1,norm_type=cv2.NORM_L1)
    m['cut']=bool(delta>28 and cv2.compareHist(ha,hb,cv2.HISTCMP_BHATTACHARYYA)>.32)
    if m['cut']:return m
    pts=cv2.goodFeaturesToTrack(p,250,.01,6)
    if pts is None or len(pts)<12:return m
    dst,st,_=cv2.calcOpticalFlowPyrLK(p,y,pts,None)
    if dst is None or st is None:return m
    back,bst,_=cv2.calcOpticalFlowPyrLK(y,p,dst,None)
    if back is None or bst is None:return m
    good=(st.ravel()==1)&(bst.ravel()==1)&(np.linalg.norm((back-pts).reshape(-1,2),axis=1)<1.5); src=pts[good].reshape(-1,2); dst=dst[good].reshape(-1,2)
    if len(src)<12:return m
    mat,inliers=cv2.estimateAffinePartial2D(src,dst,method=cv2.RANSAC,ransacReprojThreshold=2)
    if mat is None or inliers is None or inliers.mean()<.55:return m
    m['dx'],m['dy']=map(float,mat[:,2]);m['motion']=float(np.linalg.norm(mat[:,2])/w);m['match']=float(inliers.mean())
    # motion-compensated residual, compare 8x8 tiles; remove global luminance variation
    pred=cv2.warpAffine(p,mat,(w,h)); valid=cv2.warpAffine(np.ones_like(p),mat,(w,h))>0
    if valid.mean()<.5:return m
    res=y.astype(np.float32)-pred; res-=np.median(res[valid]);res=np.abs(res)
    scores=[]
    for j in range(8):
      for i in range(8):
        yy=slice(j*h//8,(j+1)*h//8);xx=slice(i*w//8,(i+1)*w//8); mask=valid[yy,xx]
        if mask.mean()>.95:scores.append((float(res[yy,xx][mask].mean()),i,j))
    if scores:
      peak,i,j=max(scores); med=float(np.median([s[0] for s in scores]));m['local']=peak-med;m['roi']=[i/8,j/8,(i+1)/8,(j+1)/8]
      predicted=cv2.transform(src.reshape(-1,1,2),mat).reshape(-1,2); rr=np.linalg.norm(dst-predicted,axis=1); inside=(src[:,0]>=i*w/8)&(src[:,0]<(i+1)*w/8)&(src[:,1]>=j*h/8)&(src[:,1]<(j+1)*h/8)
      if inside.sum()>=3 and (~inside).sum()>=10:m['local_flow']=float(np.median(rr[inside])-np.median(rr[~inside]))
    return m

def scan(path,r,db, size=(320,180)):
    w,h=size; db.execute('create table if not exists visual (i integer primary key, value text not null)'); cached={i:json.loads(v) for i,v in db.execute('select i,value from visual')}; rows=[];prev=None;prev2=None;pending=[];n=0
    with tempfile.TemporaryFile() as log:
      p=subprocess.Popen(['ffmpeg','-v','error','-nostdin','-i',str(path),'-map','0:v:0','-an','-vf',f'scale={w}:{h}:flags=area','-fps_mode','passthrough','-threads','1','-pix_fmt','bgr24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE,stderr=log)
      try:
        while True:
          raw=qc.readn(p.stdout,w*h*3)
          if not raw:break
          if len(raw)!=w*h*3:raise RuntimeError('truncated visual frame')
          frame=np.frombuffer(raw,np.uint8).reshape(h,w,3)
          if n in cached:m=cached[n]
          else:
            m=measure(prev,frame,prev2);pending.append((n,json.dumps(m,allow_nan=False)))
            if len(pending)>=100:db.executemany('insert or replace into visual values (?,?)',pending);db.commit();pending=[]
          rows.append(m);prev2,prev=prev,frame;n+=1
        if p.wait():raise RuntimeError('visual decode failed')
      finally:
        if p.poll() is None:p.kill();p.wait()
        p.stdout.close()
    db.executemany('insert or replace into visual values (?,?)',pending);db.commit()
    if n!=r.get('video',{}).get('decoded_frames'):raise RuntimeError('frame count differs from base scan')
    times={i:t for i,t,_ in r['video']['frame_checksums']} if r['video']['timestamp_mapping_valid'] else {}
    def add(cat,i,j,desc,ev,sev='P2'):
      qc.issue(r,cat,times.get(i),times.get(j+1),desc,ev,'Media' if sev=='P2' else 'Bassa',sev,i,j,'v:0')
    def grouped(cat,indices,minimum,desc,ev,sev='P2'):
      for i,j in qc.runs(indices):
        if j-i+1>=minimum:add(cat,i,j,desc,ev,sev)
    # Exclude cut neighborhoods, track high-frequency global motion reversals.
    cuts={i for i,m in enumerate(rows) if m['cut']}|{x['frame'] for x in r['video']['scene_candidates']}
    near=lambda i:any(i+k in cuts for k in (-2,-1,0,1,2))
    for i in range(1,n-1):
      a,b,c=rows[i-1:i+2]
      if not near(i):
        if abs(b['luma']-(a['luma']+c['luma'])/2)>14 and abs(a['luma']-c['luma'])<7:add('exposure_flicker',i,i,'Variazione luminosa isolata','Luma proxy; escludere flash o luce intenzionale')
        if b['local'] is not None and b['local']>23 and (a['local'] or 0)<12 and not b['cut']:add('vfx_local_discontinuity',i,i,'Residuo locale anomalo dopo compensazione del movimento',f"ROI normalizzata {b['roi']}; residuo relativo {b['local']:.1f}. Può essere occlusione/azione reale.")
    grouped('vfx_tracking_candidate',[i for i,m in enumerate(rows) if not near(i) and m['local_flow'] is not None and m['local_flow']>2.5 and (m['local'] or 0)>12],3,'Moto locale incoerente con il moto globale','Residuo di tracking proxy: possibile oggetto indipendente, tracking o compositing')
    for i in sorted(cuts):
      if i<5 or i+5>n or any(k in cuts for k in range(i-4,i+5) if k!=i):continue
      a=np.median([x['lab'] for x in rows[i-5:i]],axis=0);b=np.median([x['lab'] for x in rows[i:i+5]],axis=0)
      if abs(a[0]-b[0])>35 or np.linalg.norm(a[1:]-b[1:])>22:add('color_cut_discontinuity',i-1,i,'Differenza cromatica/esposizione tra inquadrature','Mediane Lab proxy; composizione, luce e intenzione non note','P3')
    grouped('focus_candidate',[i for i,m in enumerate(rows) if not near(i) and m['detail']<32 and m['contrast']>18],5,'Dettaglio ridotto persistente con contrasto','Laplaciano; verificare soggetto e profondità di campo','P3')
    jitter=[]
    for i in range(2,n):
      a,b=rows[i-1:i+1]
      if not near(i) and a['dx'] is not None and b['dx'] is not None:
        u=np.array([a['dx'],a['dy']]);v=np.array([b['dx'],b['dy']]);
        if np.dot(u,v)<0 and np.linalg.norm(v-u)/w>.018:jitter.append(i)
    grouped('camera_jitter',jitter,3,'Inversioni rapide di moto globale','Flusso ottico robusto; verificare handheld intenzionale')
    # Narrative review candidates are explicitly not violations of continuity.
    for a,b in zip(sorted(cuts),sorted(cuts)[1:]):
      if b-a<=4:add('continuity_short_shot',a,b-1,'Inquadratura molto breve: controllare raccordo e ritmo','Distanza fra stacchi candidati','P3')
    r['visual_v02']={'frames':n,'cached_frames_reused':sum(i in cached for i in range(n)),'proxy':[w,h],'cuts':sorted(cuts),'motion_valid_frames':sum(m['motion'] is not None for m in rows)}
    for k in ('vfx','color_intent','narrative_continuity','focus_motion'):
      qc.coverage(r,k,'parziale','Metriche proxy su ogni frame, candidati non semantici; revisione visiva e confronto sorgenti necessari.')
    return r
