import unittest,tempfile,json,datetime as dt
from pathlib import Path
from unittest.mock import patch
import update_feed as u
T={'id':'test','kind':'awards','label':'USAspending','category':'Federal awards','topic':'Test fixture','minutes':60}
NOW='2026-12-02T18:00:00+00:00'; NEXT='2026-12-02T19:00:00+00:00'
class Test(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  for k,v in {'ROOT':self.root,'STATE':self.root/'state.json','FEED':self.root/'site'/'updates.json','RAW':self.root/'raw'}.items():
   p=patch.object(u,k,v);p.start();self.addCleanup(p.stop)
 def rec(self,amount):return u.item('award1','Synthetic award','https://www.usaspending.gov/award/test','2026-10-01','Not cash paid',{'Award Amount':amount})
 def test_changes_and_dedupe(self):
  s=u.initial();self.assertEqual(u.ingest(s,T,[self.rec(100),self.rec(100)],'hash1',NOW),(1,0));self.assertEqual(s['events'][0]['change_type'],'Initial collection');self.assertEqual(u.ingest(s,T,[self.rec(100)],'hash1',NEXT),(0,0));self.assertEqual(u.ingest(s,T,[self.rec(150)],'hash2',NEXT),(0,1));self.assertEqual(s['events'][-1]['previous']['fields']['Award Amount'],100);self.assertEqual(s['events'][-1]['fields']['Award Amount'],150);self.assertEqual(s['events'][-1]['source_date'],'2026-10-01');self.assertEqual(s['events'][-1]['observed_at'],NEXT);u.publish(s,[T]);self.assertEqual(len(json.loads(u.FEED.read_text())['events']),2)
 def test_failed_source_preserves_prior(self):
  (self.root/'sources.json').write_text(json.dumps([T]));
  with patch.object(u,'collect',return_value=([self.rec(100)],'hash1')):u.run(True)
  original=u.load(u.STATE,{})
  with patch.object(u,'collect',side_effect=OSError('synthetic outage')):u.run(True)
  s=u.load(u.STATE,{});self.assertEqual(s['events'],original['events']);self.assertEqual(s['sources']['test']['last_success'],original['sources']['test']['last_success']);self.assertEqual(s['sources']['test']['status'],'Error')
 def test_schedule(self):
  self.assertFalse(u.due(T,{'last_attempt':NOW},'2026-12-02T18:59:00+00:00',False));self.assertTrue(u.due(T,{'last_attempt':NOW},NEXT,False));self.assertTrue(u.due(T,{'last_attempt':NOW},NOW,True))
 def test_rss(self):
  b=b'<rss><channel><item><title>Fixture headline</title><link>https://example.com/news</link><guid>id1</guid><source>Example</source><pubDate>Wed, 02 Dec 2026 15:00:00 GMT</pubDate><description>DO NOT REPUBLISH</description></item></channel></rss>';r=u.parse_rss(b)[0];self.assertEqual(r['source_date'],'2026-12-02');self.assertEqual(r['publisher'],'Example');self.assertNotIn('DO NOT REPUBLISH',str(r))
 def test_doc_hash_and_index(self):
  t={'kind':'document','url':'https://example.com/nlic/doc.pdf','label':'Fixture'}
  with patch.object(u,'fetch',return_value=b'%PDF-1.7 fixture'):
   rows,h=u.collect(t,'');self.assertEqual(rows[0]['fields']['sha256'],h);self.assertTrue((u.RAW/(h+'.pdf')).exists())
  with patch.object(u,'fetch',return_value=b'<html>error</html>'):
   with self.assertRaises(ValueError):u.collect(t,'')
  with patch.object(u,'fetch',return_value=b'<a href="/nlic/doc.pdf">Document</a><a href="/nlic/doc.pdf">Document</a>'):
   rows,h=u.collect({'kind':'index','url':'https://example.com/nlic/'},'');self.assertEqual(len(rows),1)
 def test_sec_contact(self):
  with self.assertRaises(RuntimeError):u.collect({'kind':'sec','query':'1849056'},'')
 def test_adapter_fields(self):
  with patch.object(u.adapters,'search',return_value=([{'raw':{'Award Amount':99,'Description':'raw description'},'key':'abc','url':'https://www.usaspending.gov/award/abc','title':'Fixture','date':'2026-12-01'}],[{'response':'original raw'}])):
   rows,h=u.collect({**T,'query':'fixture'},'');self.assertEqual(rows[0]['fields']['Award Amount'],99);self.assertNotIn('raw description',str(rows));self.assertTrue((u.RAW/(h+'.json')).exists())
 def test_unsafe_link(self):self.assertIsNone(u.item('x','unsafe','javascript:alert(1)'))
if __name__=='__main__':unittest.main()
