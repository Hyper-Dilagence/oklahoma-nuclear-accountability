"""Local, no-key public records collector. Python 3.10+, standard library only."""
import argparse, base64, csv, datetime as dt, hashlib, io, json, mimetypes, os, re, secrets, sqlite3, threading, time, urllib.parse as up, urllib.request as ur, urllib.error, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent
HOME=ROOT/'Oklahoma_Nuclear_Public_Data_Atlas.html'
STORE=ROOT/'local_evidence'; MAX=25*1024*1024
LOCK=threading.Lock(); LAST=0
SOURCES={
 'awards':('USAspending — contracts / grants','https://api.usaspending.gov/docs/endpoints'),
 'sec':('SEC EDGAR — company filings','https://www.sec.gov/search-filings/edgar-application-programming-interfaces'),
 'gleif':('GLEIF — legal entity records','https://www.gleif.org/en/lei-data/gleif-api/'),
 'grants':('Grants.gov — funding opportunities','https://grants.gov/api/api-guide'),
 'register':('Federal Register — notices and rules','https://www.federalregister.gov/developers/documentation/api/v1'),
 'epa':('EPA ECHO — facility compliance','https://echo.epa.gov/tools/web-services'),
}
def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def _open_db():
 STORE.mkdir(exist_ok=True); c=sqlite3.connect(STORE/'evidence.sqlite3');c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE IF NOT EXISTS searches(id INTEGER PRIMARY KEY, source TEXT, query TEXT, requested TEXT, status TEXT, count INTEGER, note TEXT, snapshot TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, source TEXT, title TEXT, date TEXT, url TEXT, summary TEXT, raw TEXT, retrieved TEXT, query TEXT, site TEXT DEFAULT "", state TEXT DEFAULT "Unreviewed", note TEXT DEFAULT "", attachment TEXT DEFAULT "", search_id INTEGER)');return c

from contextlib import contextmanager
@contextmanager
def db():
 c=_open_db()
 try:
  with c:yield c
 finally:c.close()

def archive(data, suffix='.json'):
 STORE.mkdir(exist_ok=True); p=STORE/(hashlib.sha256(data).hexdigest()+suffix);p.write_bytes(data);return p.name

def request(url,payload=None,contact=''):
 global LAST
 headers={'User-Agent':'OklahomaNuclearPublicDataAtlas/1.0'+(' '+contact if contact else ''),'Accept':'application/json'}
 if payload is not None:headers['Content-Type']='application/json'
 req=ur.Request(url,data=None if payload is None else json.dumps(payload).encode(),headers=headers)
 with LOCK:
  time.sleep(max(0,1-(time.monotonic()-LAST)));LAST=time.monotonic()
  with ur.urlopen(req,timeout=20) as response:
   body=response.read(MAX+1)
 if len(body)>MAX:raise ValueError('Response exceeds local 25 MB cap. Refine your search.')
 return json.loads(body)

def queryurl(base,params):return base+'?'+up.urlencode(params,doseq=True)
def rec(title,date,url,summary,raw,key):return dict(title=str(title or 'Untitled'),date=str(date or ''),url=str(url or ''),summary=str(summary or ''),raw=raw,key=str(key or ''))
def require_list(value,label):
 if not isinstance(value,list):raise ValueError('Unexpected '+label+' response shape; no results were imported.')
 return value

def search(source,q,mode='contracts',start='2015-01-01',end=None,contact='',page=1):
 end=end or dt.date.today().isoformat(); limit=25; payloads=[]; results=[]
 def get(url,body=None):
  obj=request(url,body,contact);payloads.append({'url':url,'request':body,'response':obj});return obj
 if source=='awards':
  codes=['A','B','C','D'] if mode=='contracts' else ['02','03','04','05']
  filters={'award_type_codes':codes,'time_period':[{'start_date':start,'end_date':end}],'recipient_search_text':[q]}
  fields=['Award ID','Recipient Name','Award Amount','Awarding Agency','Award Type','Start Date','End Date','Description']
  obj=get('https://api.usaspending.gov/api/v2/search/spending_by_award/',{'filters':filters,'fields':fields,'page':page,'limit':limit,'sort':'Award Amount','order':'desc','subawards':False})
  for a in require_list(obj.get('results'),'USAspending'):
   ident=a.get('generated_internal_id') or a.get('internal_id'); link='https://www.usaspending.gov/award/'+up.quote(str(ident),safe='') if ident else 'https://www.usaspending.gov/search'
   results.append(rec(str(a.get('Recipient Name') or '')+' — '+str(a.get('Award ID') or ''),a.get('Start Date'),link,'Award amount (not cash paid): '+str(a.get('Award Amount'))+' USD | '+str(a.get('Awarding Agency'))+' | '+str(a.get('Description') or ''),a,ident or a.get('Award ID')))
 elif source=='sec':
  if not re.fullmatch(r'\d{1,10}',q):raise ValueError('Use a numeric SEC CIK. The SEC company search link below helps find it; no registration needed.')
  cik=q.zfill(10); obj=get('https://data.sec.gov/submissions/CIK'+cik+'.json'); recent=obj.get('filings',{}).get('recent',{}); forms=require_list(recent.get('form'),'SEC')
  indexes=[i for i,f in enumerate(forms) if f in ('10-K','10-Q','8-K','DEF 14A','20-F','6-K','SC 13D','SC 13G','SCHEDULE 13D','SCHEDULE 13G','S-1','10-K/A','8-K/A','SC 13D/A','SC 13G/A','SCHEDULE 13D/A','SCHEDULE 13G/A')]
  for i in indexes[(page-1)*limit:page*limit]:
   a={k:v[i] for k,v in recent.items() if isinstance(v,list) and i<len(v)}; acc=a.get('accessionNumber','');doc=a.get('primaryDocument',''); url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace("-","")}/{up.quote(doc,safe="/")}'
   results.append(rec(str(obj.get('name'))+' — '+str(a.get('form')),a.get('filingDate'),url,'Filing metadata only. Open filing and exhibits to verify claims. CIK '+cik+' | '+acc,a,acc))
 elif source=='gleif':
  obj=get(queryurl('https://api.gleif.org/api/v1/lei-records',{'filter[entity.legalName]':q,'page[size]':limit,'page[number]':page}));
  for a in require_list(obj.get('data'),'GLEIF'):
   at=a.get('attributes',{});ent=at.get('entity',{});lei=at.get('lei') or a.get('id'); reg=at.get('registration',{}); name=ent.get('legalName',{}).get('name')
   results.append(rec(name,reg.get('lastUpdateDate'),'https://api.gleif.org/api/v1/lei-records/'+up.quote(str(lei),safe=''),'LEI '+str(lei)+' | '+str(ent.get('jurisdiction'))+' | Registration '+str(reg.get('status'))+'; accounting parent relationships require separate verification.',a,lei))
 elif source=='grants':
  obj=get('https://api.grants.gov/v1/api/search2',{'rows':limit,'startRecordNum':(page-1)*limit,'keyword':q,'oppStatuses':'forecasted|posted|closed|archived'});
  if obj.get('errorcode') not in (0,'0',None):raise ValueError('Grants.gov returned an application error.')
  for a in require_list(obj.get('data',{}).get('oppHits'),'Grants.gov'):
   ident=a.get('id');results.append(rec(a.get('title'),a.get('openDate'),'https://www.grants.gov/search-results-detail/'+up.quote(str(ident),safe=''),'Opportunity only, not an award or payment. '+str(a.get('agencyName'))+' | '+str(a.get('oppStatus'))+' | '+str(a.get('number')),a,ident))
 elif source=='register':
  obj=get(queryurl('https://www.federalregister.gov/api/v1/documents.json',{'conditions[term]':q,'per_page':limit,'page':page,'order':'newest','fields[]':['title','document_number','publication_date','type','abstract','html_url','pdf_url','agencies']}))
  for a in require_list(obj.get('results'),'Federal Register'):
   results.append(rec(a.get('title'),a.get('publication_date'),a.get('html_url'),str(a.get('type'))+' | '+str(a.get('abstract') or ''),a,a.get('document_number')))
 elif source=='epa':
  # Official ECHO all-facility layer discovered dynamically from the published service metadata.
  service='https://echogeo.epa.gov/arcgis/rest/services/ECHO/Facilities/MapServer'; metadata=get(service+'/layers?f=json'); candidates=[a for a in metadata.get('layers',[]) if a.get('geometryType')=='esriGeometryPoint' and {'FAC_NAME','REGISTRY_ID','FAC_CURR_COMPLIANCE_STATUS'}.issubset({f.get('name') for f in a.get('fields',[])})]
  if not candidates:raise ValueError('EPA facility layer not found; use the ECHO public portal.')
  layer=next((a for a in candidates if 'all' in a.get('name','').lower()),candidates[0]);fields='REGISTRY_ID,FAC_NAME,FAC_CITY,FAC_STATE,FAC_CURR_COMPLIANCE_STATUS,FAC_TOTAL_PENALTIES,FAC_INSPECTION_COUNT'
  obj=get(queryurl(service+'/'+str(int(layer['id']))+'/query',{'where':"UPPER(FAC_NAME) LIKE '%"+q.upper().replace("'","''").replace('%','').replace('_','')+"%'",'outFields':fields,'returnGeometry':'false','resultOffset':(page-1)*limit,'resultRecordCount':limit,'orderByFields':'OBJECTID','f':'json'}))
  if 'error' in obj:raise ValueError('EPA query returned an error: '+str(obj['error'].get('message','')))
  for feature in require_list(obj.get('features'),'EPA'):
   a=feature.get('attributes',{});ident=a.get('REGISTRY_ID');results.append(rec(a.get('FAC_NAME'),'','https://echo.epa.gov/detailed-facility-report?fid='+up.quote(str(ident),safe=''),str(a.get('FAC_CITY'))+', '+str(a.get('FAC_STATE'))+' | Reported environmental compliance: '+str(a.get('FAC_CURR_COMPLIANCE_STATUS'))+' | EPA penalty field: '+str(a.get('FAC_TOTAL_PENALTIES'))+' (not nuclear-specific; review original report)',a,ident))
 else:raise ValueError('Unknown source')
 return results,payloads

def run_search(p):
 source=p.get('source');q=str(p.get('q','')).strip();page=int(p.get('page',1));start=str(p.get('start','2015-01-01'));end=str(p.get('end') or dt.date.today().isoformat());contact=str(p.get('contact','')).strip()
 if source not in SOURCES or not 2<=len(q)<=160 or not 1<=page<=20:raise ValueError('Choose a source, a 2–160 character search, and page 1–20.')
 if len(contact)>160 or any(ord(c)<32 or ord(c)>126 for c in contact):raise ValueError('Invalid SEC contact header.')
 if dt.date.fromisoformat(start)>dt.date.fromisoformat(end):raise ValueError('Start must precede end.')
 with db() as c:
  sid=c.execute('INSERT INTO searches(source,query,requested,status,count,note,snapshot) VALUES(?,?,?,?,?,?,?)',(source,q,now(),'Running',0,'','')).lastrowid
 try:
  result,raw=search(source,q,p.get('mode','contracts'),start,end,contact,page); snapshot=archive(json.dumps(raw,ensure_ascii=False,indent=2).encode()); rows=[]
  with db() as c:
   for a in result:
    ident=hashlib.sha256((source+'|'+(a['key'] or a['url'] or a['title'])+'|'+json.dumps(a['raw'],sort_keys=True,ensure_ascii=False)).encode()).hexdigest()[:32]
    c.execute('INSERT OR IGNORE INTO evidence(id,source,title,date,url,summary,raw,retrieved,query,search_id) VALUES(?,?,?,?,?,?,?,?,?,?)',(ident,source,a['title'],a['date'],a['url'],a['summary'],json.dumps(a['raw'],ensure_ascii=False),now(),q,sid));rows.append(ident)
   c.execute('UPDATE searches SET status=?,count=?,note=?,snapshot=? WHERE id=?',('Success',len(rows),'Page '+str(page)+'; no automatic verification.',snapshot,sid))
  return {'count':len(rows),'ids':rows,'search_id':sid,'message':'Retrieved '+str(len(rows))+' records; saved raw response and queued new versions for review.'}
 except Exception as e:
  with db() as c:c.execute('UPDATE searches SET status=?,note=? WHERE id=?',('Failed',str(e)[:500],sid))
  raise

def listing():
 with db() as c:return {'evidence':[dict(x) for x in c.execute('SELECT id,source,title,date,url,summary,retrieved,query,site,state,note,attachment,search_id FROM evidence ORDER BY retrieved DESC LIMIT 2000')],'logs':[dict(x) for x in c.execute('SELECT * FROM searches ORDER BY id DESC LIMIT 100')]}
def import_file(p):
 name=Path(str(p.get('name',''))).name; ext=Path(name).suffix.lower(); data=base64.b64decode(p.get('data',''),validate=True)
 if ext not in ('.pdf','.csv','.json','.txt','.xlsx','.zip') or len(data)>20*1024*1024:raise ValueError('Supported imports: PDF, CSV, JSON, TXT, XLSX, ZIP, up to 20 MB. Larger files can remain in the document library.')
 if ext=='.pdf' and not data.startswith(b'%PDF-'):raise ValueError('Not a PDF file.')
 saved=archive(data,ext); ident=hashlib.sha256(data).hexdigest()[:32]; summary='Locally imported file; content not automatically verified or parsed. Original bytes preserved.'
 with db() as c:c.execute('INSERT OR IGNORE INTO evidence(id,source,title,date,url,summary,raw,retrieved,query,attachment) VALUES(?,?,?,?,?,?,?,?,?,?)',(ident,'import',name,'','',summary,'{}',now(),'manual import',saved))
 return {'id':ident,'message':'Original file archived for manual review.'}

TOKEN=secrets.token_urlsafe(32)
class Handler(BaseHTTPRequestHandler):
 def send(self,data,status=200,typ='application/json; charset=utf-8',download=None):
  if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
  if download:self.send_header('Content-Disposition','attachment; filename="'+download+'"')
  self.end_headers();self.wfile.write(data)
 def allowed(self):return self.headers.get('Host') in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port))
 def do_GET(self):
  if not self.allowed():return self.send({'error':'Local host only'},403)
  path=up.urlparse(self.path).path
  try:
   if path=='/api/status':return self.send({'ok':True,'token':TOKEN,'sources':SOURCES,'storage':'local_evidence/evidence.sqlite3'})
   if path=='/api/evidence':return self.send(listing())
   if path=='/api/export':
    with db() as c:return self.send({'evidence':[dict(x) for x in c.execute('SELECT * FROM evidence')],'searches':[dict(x) for x in c.execute('SELECT * FROM searches')]},download='public_data_evidence.json')
   if path.startswith('/api/raw/'):
    ident=path.split('/')[-1];
    with db() as c:r=c.execute('SELECT raw FROM evidence WHERE id=?',(ident,)).fetchone()
    return self.send(json.loads(r['raw']) if r else {'error':'Not found'},200 if r else 404)
   if path.startswith('/api/file/'):
    name=path.split('/')[-1]
    if not re.fullmatch(r'[a-f0-9]{64}\.(json|pdf|csv|txt|xlsx|zip)',name):return self.send({'error':'Not found'},404)
    f=STORE/name;return self.send(f.read_bytes(),typ='application/octet-stream',download=name)
   if path in ('/','/'+HOME.name):return self.send(HOME.read_bytes(),typ='text/html; charset=utf-8')
   if path.startswith('/documents/') or path.startswith('/archive/'):
    f=(ROOT/up.unquote(path[1:])).resolve();
    if f.is_file() and (ROOT/path.split('/')[1]).resolve() in f.parents:return self.send(f.read_bytes(),typ=mimetypes.guess_type(str(f))[0] or 'application/octet-stream')
   return self.send({'error':'Not found'},404)
  except Exception as e:return self.send({'error':str(e)[:500]},400)
 def do_POST(self):
  if not self.allowed() or self.headers.get('X-Atlas-Token')!=TOKEN or self.headers.get('Origin') not in ('http://127.0.0.1:'+str(self.server.server_port),'http://localhost:'+str(self.server.server_port)) or 'application/json' not in self.headers.get('Content-Type',''):return self.send({'error':'Local same-origin session required'},403)
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<30*1024*1024:raise ValueError('Invalid request size')
   p=json.loads(self.rfile.read(length));path=up.urlparse(self.path).path
   if path=='/api/search':return self.send(run_search(p))
   if path=='/api/import':return self.send(import_file(p))
   if path=='/api/review':
    if p.get('state') not in ('Unreviewed','Reviewed — relevant','Reviewed — unrelated','Needs more evidence'):raise ValueError('Invalid review state')
    site=str(p.get('site',''));note=str(p.get('note',''))[:5000]
    if site and (not site.isdigit() or not 1<=int(site)<=73):raise ValueError('Invalid site')
    with db() as c:c.execute('UPDATE evidence SET state=?,site=?,note=? WHERE id=?',(p['state'],site,note,p['id']))
    return self.send({'ok':True})
   return self.send({'error':'Not found'},404)
  except Exception as e:return self.send({'error':str(e)[:500]},400)

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--no-browser',action='store_true');args=parser.parse_args();db().close();server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);url=f'http://127.0.0.1:{server.server_port}/';print('Open '+url+' | Ctrl+C to stop. No accounts or keys.');
 if not args.no_browser:threading.Timer(.5,lambda:webbrowser.open(url)).start()
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
