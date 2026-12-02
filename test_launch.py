import tempfile, unittest, hashlib
from pathlib import Path
import launch_config as l, deployment_check as d
class TestLaunch(unittest.TestCase):
 def test_staging_preserves_reviewed_data(self):
  with tempfile.TemporaryDirectory() as tmp:
   dest=Path(tmp)/'site';l.stage(d.ROOT,dest,'https://example.invalid/atlas/','example/atlas',True)
   a=(dest/'index.html').read_text(encoding="utf-8");b=(d.ROOT/'site/index.html').read_text(encoding="utf-8")
   self.assertEqual(d.blocks(a),d.blocks(b));self.assertIn('https://example.invalid/atlas/social-preview.png',a);self.assertIn('https://github.com/example/atlas/issues/new?template=correction.md',a);self.assertNotIn('example.invalid',b)
 def test_disabled_issues(self):
  with tempfile.TemporaryDirectory() as tmp:
   dest=Path(tmp)/'site';l.stage(d.ROOT,dest,'https://example.invalid/atlas','example/atlas',False);self.assertNotIn('https://github.com/example/atlas/issues/new',(dest/'index.html').read_text(encoding="utf-8"))
 def test_invalid_coordinates(self):
  for url in ('http://example.invalid','https://user:pass@example.invalid','https://example.invalid/?query=1','https://example.invalid/\n'):
   with self.assertRaises(ValueError):l.coordinates(url,'example/atlas')
  with self.assertRaises(ValueError):l.coordinates('https://example.invalid','../bad')
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as tmp:
   with self.assertRaises(ValueError):l.stage(d.ROOT,Path(tmp),'https://example.invalid','example/atlas',True)
if __name__=='__main__':unittest.main()
