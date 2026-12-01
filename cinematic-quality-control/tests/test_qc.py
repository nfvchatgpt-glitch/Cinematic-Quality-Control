import json, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
QC_SCRIPT=ROOT/'scripts/qc.py'
class QC(unittest.TestCase):
 def test_export_and_compare(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); n=50; w=160; h=90; rng=np.random.default_rng(42)
   # moving high-detail pattern, inserted black frame, flash, duplicates and freeze.
   base=rng.integers(80,180,(h,w),dtype=np.uint8)
   a=np.array([np.roll(base,i*3,axis=1) for i in range(n)])
   a[5]=0; a[10]=255; a[11]=a[9]; a[20]=a[19]; a[30:35]=a[29]
   (p/'frames.raw').write_bytes(a.tobytes()); sr=48000; t=np.arange(sr*2)/sr; audio=(np.sin(2*np.pi*440*t)*10000).astype('<i2');audio[24000:52800]=0;audio[72000:76800]=32767
   with wave.open(str(p/'audio.wav'),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes(audio.tobytes())
   def encode(name,frames):
    (p/'frames.raw').write_bytes(frames.tobytes());subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','gray','-s','160x90','-r','25','-i',str(p/'frames.raw'),'-i',str(p/'audio.wav'),'-c:v','ffv1','-c:a','pcm_s16le',str(p/name)],check=True)
   def scan(name,folder):
    subprocess.run([sys.executable,str(QC_SCRIPT),'scan',str(p/name),'--output',str(p/folder)],check=True);return json.loads((p/folder/'report.json').read_text())
   encode('bad.mkv',a);r=scan('bad.mkv','bad');self.assertEqual(r['video']['decoded_frames'],50);self.assertTrue(r['video']['timestamp_mapping_valid']);self.assertEqual(r['coverage']['lip_sync']['status'],'non verificabile')
   def match(cat,idx):return any(x['category']==cat and x['frame_start']<=idx<=x['frame_end_inclusive'] for x in r['issues'])
   self.assertTrue(match('black_frame',5),r['issues']);self.assertTrue(match('flash_frame',10));self.assertTrue(match('duplicate_frame',20));self.assertTrue(match('freeze',33));self.assertTrue(any(x['category']=='silence' for x in r['issues']));self.assertTrue(any(x['category']=='near_full_scale' for x in r['issues']))
   self.assertAlmostEqual(r['audio'][0]['duration_s'],2);self.assertIsNotNone(r['audio'][0]['integrated_lufs'])
   clean=np.array([np.roll(base,i*3,axis=1) for i in range(n)]);encode('clean.mkv',clean);s=scan('clean.mkv','clean');self.assertFalse(any(x['category'] in ('black_frame','flash_frame','duplicate_frame','freeze') for x in s['issues']))
   subprocess.run([sys.executable,str(QC_SCRIPT),'compare',str(p/'clean/report.json'),str(p/'bad/report.json'),'--output',str(p/'compare')],check=True);c=json.loads((p/'compare/report.json').read_text());self.assertTrue(c['comparison']['aligned_index_pts']);self.assertTrue(c['issues']);self.assertTrue((p/'bad/report.html').exists());self.assertTrue((p/'bad/issues.csv').exists())
if __name__=='__main__':unittest.main(verbosity=2)
