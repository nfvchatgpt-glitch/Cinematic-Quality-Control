import json, tempfile, subprocess, sys, unittest, sqlite3
from pathlib import Path
from types import SimpleNamespace
import numpy as np, cv2
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from visual_qc import measure
from lip_sync import estimate,drift,decode
from resolve_markers import plan
from qc_v02 import scan
class V02(unittest.TestCase):
 def test_model_embedding_offset_math(self):
  rng=np.random.default_rng(16);v=rng.normal(size=(120,32))
  for lag in range(-4,5):
   a=np.roll(v,lag,axis=0);m=estimate(v,a);self.assertEqual(m['lag_model_frames'],lag);self.assertEqual(m['offset_ms'],40*lag);self.assertFalse(m['boundary'])
  self.assertTrue(estimate(v,np.roll(v,10,axis=0))['boundary'])
 def test_drift_math(self):
  rows=[dict(start_s=i*4,end_s=i*4+4,offset_ms=40*i,quality='candidate') for i in range(8)];self.assertTrue(drift(rows)['candidate']);self.assertAlmostEqual(drift(rows)['slope_ms_per_s'],10)
  for r in rows:r['offset_ms']=40
  self.assertFalse(drift(rows)['candidate'])
 def test_local_residual_and_motion(self):
  rng=np.random.default_rng(9);im=rng.integers(30,210,(180,320,3),dtype=np.uint8);clean=measure(im,im,None);bad=im.copy();bad[60:100,100:145]=245;m=measure(im,bad,None);self.assertLess(clean['local'],1);self.assertGreater(m['local'],23)
  moved=cv2.warpAffine(im,np.float32([[1,0,6],[0,1,-3]]),(320,180));m=measure(im,moved,None);self.assertAlmostEqual(m['dx'],6,delta=1);self.assertAlmostEqual(m['dy'],-3,delta=1)
 def test_marker_plan(self):
  report={'video':{'timestamp_mapping_valid':True,'variable_pts_intervals':False,'decoded_frames':100},'metadata':{'streams':[{'codec_type':'video','avg_frame_rate':'25/1'}]},'issues':[dict(id='QC-1',frame_start=10,frame_end_inclusive=11,track='v:0',start_s=.4,description='test',severity='P1',confidence='Media',category='test'),dict(id='QC-2',frame_start=None,track='audio stream 1')]}
  inv={'project':'p','timeline':'t','start_frame':90000,'end_frame':90100,'frame_rate':'25','tracks':[{'type':'video','index':1,'items':[{'name':'clip','start_frame':90000,'end_frame':90100}]}],'markers':{'10':{}}}
  r=plan(report,inv);self.assertEqual(r['markers'][0]['frameId'],10);self.assertEqual(r['markers'][0]['timeline_absolute_frame'],90010);self.assertEqual(r['markers'][0]['clip_candidates'][0]['name'],'clip');self.assertTrue(r['markers'][0]['existing_collision']);self.assertEqual(r['skipped'],['QC-2']);report['video']['variable_pts_intervals']=True
  with self.assertRaises(ValueError):plan(report,inv)
 def test_cache_visual_pipeline(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);rng=np.random.default_rng(2);base=rng.integers(45,180,(180,320,3),dtype=np.uint8);frames=np.stack([base.copy() for i in range(125)]);frames[20]=np.clip(base.astype(int)+26,0,255);frames[40,60:100,100:145]=245;frames[65:]=np.clip(base.astype(int)+60,0,255);(p/'raw').write_bytes(frames.tobytes());src=p/'input.mkv'
   subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','320x180','-r','25','-i',str(p/'raw'),'-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=5','-c:v','ffv1','-c:a','pcm_s16le',str(src)],check=True)
   def run(n):return scan(SimpleNamespace(input=str(src),output=str(p/n),cache=str(p/'cache'),config=str(ROOT/'config/default.json'),spec=None,mode='export'))
   r=run('first');self.assertEqual(r['visual_v02']['frames'],125);self.assertFalse(r['cache']['base_reused']);cats={i['category'] for i in r['issues']};self.assertIn('exposure_flicker',cats);self.assertIn('vfx_local_discontinuity',cats)
   db=next((p/'cache').glob('*/visual.sqlite'))
   with sqlite3.connect(db) as c:c.execute('delete from visual where i>=100')
   s=run('resume');self.assertTrue(s['cache']['base_reused']);self.assertEqual(s['visual_v02']['cached_frames_reused'],100);self.assertEqual(r['issues'],s['issues']);t=run('repeat');self.assertEqual(t['visual_v02']['cached_frames_reused'],125)
   v,a=decode(src,0,3,[0,0,224,180],0);self.assertEqual(v.shape,(75,224,224,3));self.assertEqual(len(a),48000)
if __name__=='__main__':unittest.main()

class Integration(unittest.TestCase):
 def test_inventory_readonly_mock(self):
  from resolve_inventory import collect
  class R:
   def GetVersionString(self):return 'mock'
  class Project:
   def GetName(self):return 'project'
  class Timeline:
   def GetName(self):return 'timeline'
   def GetStartFrame(self):return 90000
   def GetEndFrame(self):return 90100
   def GetStartTimecode(self):return '01:00:00:00'
   def GetSetting(self,key):return '25'
   def GetMarkers(self):return {10:{'name':'existing'}}
   def GetTrackCount(self,typ):return 1 if typ=='video' else 0
   def GetItemListInTrack(self,typ,i):return []
  d=collect(R(),Project(),Timeline());self.assertEqual(d['start_frame'],90000);self.assertEqual(d['markers'][10]['name'],'existing');self.assertEqual(len(d['tracks']),1)
 def test_merge_hash_and_candidate(self):
  from merge_lipsync import merge
  r={'sha256':'x','issues':[],'coverage':{}};s={'source_sha256':'x','shots':[{'shot':{'roi':[0,0,224,224]},'windows':[{'quality':'candidate','start_s':0,'end_s':4,'offset_ms':80,'confidence_raw':5}]}]}
  self.assertEqual(merge(r,s)['issues'][0]['category'],'lip_sync_candidate');self.assertEqual(r['coverage']['lip_sync']['status'],'parziale');s['source_sha256']='y'
  with self.assertRaises(ValueError):merge(r,s)
