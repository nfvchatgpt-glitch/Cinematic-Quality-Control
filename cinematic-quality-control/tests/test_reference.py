import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from audio_reference import lag
class Reference(unittest.TestCase):
 def test_shifts(self):
  rng=np.random.default_rng(42); sr=16000; fps=25; ref=rng.normal(size=sr*2); pad=sr//2
  for frames in range(-4,5):
   target=rng.normal(size=len(ref)+2*pad)*.02; shift=round(frames*sr/fps);target[pad+shift:pad+shift+len(ref)]+=ref
   r=lag(ref,target,pad,pad);self.assertEqual(r['lag_samples'],shift);self.assertEqual(r['confidence'],'Alta')
 def test_silence(self):self.assertIsNone(lag(np.zeros(100),np.zeros(300),100,100))
if __name__=='__main__':unittest.main(verbosity=2)
