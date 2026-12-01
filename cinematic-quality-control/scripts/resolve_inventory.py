#!/usr/bin/env python3
"""Read-only Resolve inventory; requires supported external scripting and running Resolve."""
import argparse, importlib, json, os, sys
from pathlib import Path

def safe(o,method,*args):
 try:return getattr(o,method)(*args)
 except Exception:return None

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
 api=os.environ.get('RESOLVE_SCRIPT_API') or str(Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting')
 sys.path.insert(0,str(Path(api)/'Modules'))
 try:m=importlib.import_module('DaVinciResolveScript');r=m.scriptapp('Resolve')
 except Exception as e:raise SystemExit(f'API Resolve non accessibile: {e}')
 if not r:raise SystemExit('Resolve non connesso: verificare installazione, edizione e impostazioni scripting.')
 pm=r.GetProjectManager();proj=pm.GetCurrentProject() if pm else None;tl=proj.GetCurrentTimeline() if proj else None
 if not tl:raise SystemExit('Nessuna timeline corrente accessibile.')
 result=collect(r,proj,tl)
 with Path(a.output).open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
 print(a.output)
def collect(r,proj,tl):
 result={'project':safe(proj,'GetName'),'timeline':safe(tl,'GetName'),'start_frame':safe(tl,'GetStartFrame'),'end_frame':safe(tl,'GetEndFrame'),'start_timecode':safe(tl,'GetStartTimecode'),'frame_rate':safe(tl,'GetSetting','timelineFrameRate'),'tracks':[],'markers':safe(tl,'GetMarkers'),'timeline_id':safe(tl,'GetUniqueId'),'resolve_version':safe(r,'GetVersionString'),'limitations':'Inventory only; does not inspect rendered frames, actual sound, compositing or lip-sync. GetEnd semantics must be checked against Resolve version.'}
 for typ in ('video','audio','subtitle'):
  for i in range(1,(safe(tl,'GetTrackCount',typ) or 0)+1):
   row={'type':typ,'index':i,'name':safe(tl,'GetTrackName',typ,i),'enabled':safe(tl,'GetIsTrackEnabled',typ,i),'items':[]}
   for item in safe(tl,'GetItemListInTrack',typ,i) or []:
    media=safe(item,'GetMediaPoolItem');row['items'].append({'name':safe(item,'GetName'),'start_frame':safe(item,'GetStart'),'end_frame':safe(item,'GetEnd'),'duration_frames':safe(item,'GetDuration'),'source_path':safe(media,'GetClipProperty','File Path') if media else None,'enabled':safe(item,'GetClipEnabled')})
   result['tracks'].append(row)
 return result
if __name__=='__main__':main()
