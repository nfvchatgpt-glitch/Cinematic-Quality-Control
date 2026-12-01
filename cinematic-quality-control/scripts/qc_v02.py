"""Extension orchestrator, original v0.1 CLI remains unchanged."""
import argparse, json, sqlite3, hashlib, subprocess, sys, os, shutil, tempfile
from pathlib import Path
from types import SimpleNamespace
import qc
ROOT=qc.ROOT

def atomic(p,data):
    p=Path(p); fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.tmp-')
    try:
      with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,allow_nan=False);f.flush();os.fsync(f.fileno())
      os.replace(tmp,p)
    finally:
      if os.path.exists(tmp):os.unlink(tmp)

def scan(a):
    p=Path(a.input).resolve();out=Path(a.output).resolve()
    if out.exists() and any((out/n).exists() for n in ('report.json','issues.csv','report.html')):raise ValueError('Report esistente: usare altra directory')
    import cv2, numpy as np
    config=Path(a.config).read_bytes(); spec=Path(a.spec).read_bytes() if a.spec else b''
    engine=hashlib.sha256(b''.join(x.read_bytes() for x in sorted((ROOT/'scripts').glob('*.py')))).hexdigest()
    meta={'source_sha256':qc.filehash(p),'engine':engine,'config_sha256':hashlib.sha256(config).hexdigest(),'spec_sha256':hashlib.sha256(spec).hexdigest(),'mode':a.mode,'opencv':cv2.__version__,'numpy':np.__version__,'ffmpeg':qc.run(['ffmpeg','-version']).splitlines()[0]}
    key=hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest(); cache=Path(a.cache).resolve()/key;cache.mkdir(parents=True,exist_ok=True)
    base=cache/'base.json'; hit=base.exists()
    if hit:r=json.loads(base.read_text(encoding='utf-8'))
    else:
      with tempfile.TemporaryDirectory(dir=cache) as d:
        r=qc.analyze(SimpleNamespace(input=str(p),output=d,config=a.config,mode=a.mode,spec=a.spec))
      if not any(x['category'] in ('analysis_failure','decode_error') for x in r['issues']):atomic(base,r)
    r['source']=str(p); r['schema_version']=2;r['cache']={'key':key,'base_reused':hit,'scope':'exact-content only; partial visual rows checkpoint every 100 frames; decoder replay on resume'}
    try:
      from visual_qc import scan as visual
      with sqlite3.connect(cache/'visual.sqlite',timeout=30) as db:visual(p,r,db)
    except Exception as e:qc.coverage(r,'visual_v02','parziale',str(e));qc.issue(r,'analysis_failure',None,None,'Visual QC incompleto',str(e),'Confermato','P1')
    if qc.filehash(p)!=meta['source_sha256']:
      shutil.rmtree(cache)
      raise RuntimeError('Input changed during scan; cache discarded, rerun with immutable source')
    qc.write_reports(r,out);print(out/'report.json');return r

def doctor():
    import importlib.util
    d={'ffmpeg':shutil.which('ffmpeg'),'ffprobe':shutil.which('ffprobe'),'opencv':bool(importlib.util.find_spec('cv2')),'torch':bool(importlib.util.find_spec('torch')),'cuda':False}
    if d['torch']:
      import torch
      d['cuda']=torch.cuda.is_available();d['cuda_device']=torch.cuda.get_device_name(0) if d['cuda'] else None
    print(json.dumps(d,indent=2));return d

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True);a=s.add_parser('scan');a.add_argument('input');a.add_argument('--output',required=True);a.add_argument('--cache',required=True);a.add_argument('--config',default=str(ROOT/'config/default.json'));a.add_argument('--spec');a.add_argument('--mode',choices=['export','final'],default='export');s.add_parser('doctor');a=p.parse_args();scan(a) if a.cmd=='scan' else doctor()
if __name__=='__main__':main()
