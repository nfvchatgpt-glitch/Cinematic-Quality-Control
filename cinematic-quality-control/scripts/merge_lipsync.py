"""Merge model candidates into existing QC report, preserving coverage and originals."""
import argparse,json
from pathlib import Path
import qc

def merge(r,s):
 if not r.get('sha256') or r['sha256']!=s.get('source_sha256'):raise ValueError('Different source hashes')
 r['lip_sync_v02']=s;count=0;total=0
 for shot in s['shots']:
  for w in shot['windows']:
   total+=1
   if w['quality']=='candidate':
    count+=1
    if abs(w['offset_ms'])>=40:qc.issue(r,'lip_sync_candidate',w['start_s'],w['end_s'],f"Possibile audio {'in ritardo' if w['offset_ms']>0 else 'in anticipo'}: {abs(w['offset_ms'])} ms",f"SyncNet griglia 25 fps; confidence {w['confidence_raw']:.2f} non calibrata; ROI {shot['shot']['roi']}",'Media','P1',track='AV')
  d=shot.get('drift')
  if d and d['candidate']:qc.issue(r,'lip_sync_drift_candidate',shot['shot']['start_s'],shot['shot']['end_s'],f"Possibile drift: {d['slope_ms_per_s']:.2f} ms/s",f"Theil-Sen su {d['windows']} finestre non sovrapposte, da validare",'Media','P1',track='AV')
 qc.coverage(r,'lip_sync','parziale' if count else 'non verificabile',f'{count}/{total} finestre candidate; solo ROI selezionate, modello non calibrato, non prova di sync.')
 return r

def main():
 p=argparse.ArgumentParser();p.add_argument('report');p.add_argument('lipsync');p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output)
 if any((out/n).exists() for n in ('report.json','issues.csv','report.html')):raise ValueError('Output exists')
 r=merge(json.loads(Path(a.report).read_text(encoding='utf-8')),json.loads(Path(a.lipsync).read_text(encoding='utf-8')));qc.write_reports(r,out)
if __name__=='__main__':main()
