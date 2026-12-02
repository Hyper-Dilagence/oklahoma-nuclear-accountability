import json,unittest,tempfile,shutil
from pathlib import Path
import deployment_check as d
class TestDeploy(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  shutil.copytree(d.ROOT/'site',self.root/'site')
  for name in ('sources.json','verified_payload_hashes.json'):shutil.copy(d.ROOT/name,self.root/name)
 def test_valid(self):self.assertEqual(d.check(self.root)['targets'],17)
 def test_unexpected_public_file(self):
  (self.root/'site'/'private-notes.txt').write_text('fixture');self.assertRaises(ValueError,d.check,self.root)
 def test_reviewed_payload_changed(self):
  p=self.root/'verified_payload_hashes.json';x=json.loads(p.read_text());x['data']='bad';p.write_text(json.dumps(x));self.assertRaises(ValueError,d.check,self.root)
 def test_bad_feed(self):
  p=self.root/'site'/'updates.json';x=json.loads(p.read_text());x['sources'].pop();p.write_text(json.dumps(x));self.assertRaises(ValueError,d.check,self.root)
if __name__=='__main__':unittest.main()
