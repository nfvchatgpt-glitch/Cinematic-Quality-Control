"""Read-only marker plan: JSON/CSV; no call to AddMarker or other mutation."""
import argparse,json,csv,math
from pathlib import Path
from fractions import Fraction

def plan(report,inventory,offset_frames=0):
    v=report.get('video',{}); fps=Fraction(str(inventory['frame_rate'])); start=int(inventory['start_frame']);end=int(inventory['end_frame']);rows=[];skipped=[]
    if not v.get('timestamp_mapping_valid'):raise ValueError('unverified timestamps')
    streams=[s for s in report['metadata']['streams'] if s['codec_type']=='video'];source=Fraction(streams[0]['avg_frame_rate']);
    if abs(float(source-fps))>.01 or v.get('variable_pts_intervals') is not False:raise ValueError('FPS/VFR mismatch')
    count=v['decoded_frames'];
    if offset_frames<0 or offset_frames+count>end-start:raise ValueError('Export exceeds conservative timeline bounds')
    for i in report['issues']:
      f=i.get('frame_start');last=i.get('frame_end_inclusive');t=i.get('start_s')
      if i.get('track')!='v:0' or f is None or t is None or not 0<=f<count or abs(t-f/float(source))>.002:skipped.append(i['id']);continue
      pos=offset_frames+f;duration=max(1,(last if last is not None else f)-f+1)
      clips=[{'track':tr['index'],'name':it['name']} for tr in inventory['tracks'] if tr['type']=='video' and tr.get('enabled') is not False for it in tr['items'] if it.get('enabled') is not False and it.get('start_frame') is not None and it.get('end_frame') is not None and it['start_frame']<=start+pos<it['end_frame']]
      rows.append({'frameId':pos,'timeline_absolute_frame':start+pos,'color':{'P0':'Red','P1':'Orange','P2':'Yellow','P3':'Blue'}.get(i['severity'],'Blue'),'name':i['id']+' '+i['category'],'note':i['description']+' | '+i['confidence'],'duration':duration,'customData':i['id'],'clip_candidates':clips})
    # Resolve supports one marker per position; group rather than overwrite.
    merged={}
    for row in rows:
      f=row['frameId']
      if f not in merged:merged[f]=row
      else:
        old=merged[f];old['name']+=' / '+row['name'];old['note']+='\n'+row['note'];old['duration']=max(old['duration'],row['duration']);old['customData']+=','+row['customData'];colors=['Blue','Yellow','Orange','Red'];old['color']=max((old['color'],row['color']),key=colors.index)
    existing={int(float(k)) for k in (inventory.get('markers') or {})};return {'project':inventory['project'],'timeline':inventory['timeline'],'timeline_start_frame':start,'fps':str(fps),'markers':[dict(x,existing_collision=f in existing) for f,x in sorted(merged.items())],'skipped':skipped,'warning':'Plan only. No import. Offset explicitly asserted by operator; clip candidates are overlapping video layers, not proven visible.'}

def main():
 p=argparse.ArgumentParser();p.add_argument('report');p.add_argument('inventory');p.add_argument('--output',required=True);p.add_argument('--offset-frames',type=int,required=True);p.add_argument('--confirm-mapping',action='store_true',required=True);a=p.parse_args();d=plan(json.loads(Path(a.report).read_text()),json.loads(Path(a.inventory).read_text()),a.offset_frames);out=Path(a.output);csvpath=out.with_suffix('.csv');
 if out.exists() or csvpath.exists():raise ValueError('Output exists')
 with out.open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
 with csvpath.open('x',encoding='utf-8-sig',newline='') as f:
  keys=['frameId','timeline_absolute_frame','color','name','note','duration','customData','existing_collision','clip_candidates'];w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(d['markers'])
if __name__=='__main__':main()
