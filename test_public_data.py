import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import public_data as p
class Test(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.old=p.STORE;p.STORE=Path(self.tmp.name)
 def tearDown(self):p.STORE=self.old;self.tmp.cleanup()
 def test_awards_review_and_dedupe(self):
  raw={'results':[{'Award ID':'TEST-ONLY','Recipient Name':'Synthetic test company','Award Amount':100,'Start Date':'2025-01-01','generated_internal_id':'test-id'}]}
  with patch.object(p,'request',return_value=raw):
   a=p.run_search({'source':'awards','q':'Synthetic test company'});b=p.run_search({'source':'awards','q':'Synthetic test company'})
  self.assertEqual(a['ids'],b['ids']);self.assertEqual(len(p.listing()['evidence']),1);self.assertEqual(len(p.listing()['logs']),2)
 def test_sec(self):
  obj={'name':'Synthetic','filings':{'recent':{'form':['8-K'],'accessionNumber':['0000000000-26-000001'],'primaryDocument':['test.htm'],'filingDate':['2026-01-01']}}}
  with patch.object(p,'request',return_value=obj):self.assertEqual(len(p.search('sec','123')[0]),1)
 def test_gleif(self):
  obj={'data':[{'id':'TEST','attributes':{'entity':{'legalName':{'name':'Synthetic'}},'registration':{'status':'ISSUED'}}}]}
  with patch.object(p,'request',return_value=obj):self.assertEqual(len(p.search('gleif','Synthetic')[0]),1)
 def test_grants(self):
  with patch.object(p,'request',return_value={'errorcode':0,'data':{'oppHits':[{'id':'123','title':'Synthetic'}]}}):self.assertEqual(len(p.search('grants','Synthetic')[0]),1)
 def test_register(self):
  with patch.object(p,'request',return_value={'results':[{'title':'Synthetic','document_number':'test'}]}):self.assertEqual(len(p.search('register','Synthetic')[0]),1)
 def test_epa(self):
  meta={'layers':[{'id':1,'name':'All Facilities','geometryType':'esriGeometryPoint','fields':[{'name':x} for x in ['FAC_NAME','REGISTRY_ID','FAC_CURR_COMPLIANCE_STATUS']]}]}
  with patch.object(p,'request',side_effect=[meta,{'features':[{'attributes':{'REGISTRY_ID':'test','FAC_NAME':'Synthetic'}}]}]):self.assertEqual(len(p.search('epa','Synthetic')[0]),1)
 def test_fail(self):
  with patch.object(p,'request',side_effect=OSError('synthetic failure')):
   with self.assertRaises(OSError):p.run_search({'source':'awards','q':'Synthetic'})
  self.assertEqual(p.listing()['logs'][0]['status'],'Failed');self.assertEqual(len(p.listing()['evidence']),0)
 def test_import(self):
  import base64
  p.import_file({'name':'test.txt','data':base64.b64encode(b'Synthetic text').decode()});self.assertEqual(len(p.listing()['evidence']),1)
if __name__=='__main__':unittest.main()
