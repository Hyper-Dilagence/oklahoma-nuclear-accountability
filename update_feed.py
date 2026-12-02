"""Scheduled public-source metadata collector. Stdlib only; never edits verified atlas data."""
import argparse, datetime as dt, hashlib, json, os, re, time, urllib.parse as up, urllib.request as ur, xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
from email.utils import parsedate_to_datetime
import public_data as adapters
ROOT=Path(__file__).resolve().parent
UTC=dt.timezone.utc
MAX=12*1024*1024
CAP=5000
LIMIT=300
STATE=ROOT/'update_state.json'; FEED=ROOT/'site'/'updates.json'; RAW=ROOT/'raw_updates'

def stamp(): return dt.datetime.now(UTC).isoformat(timespec='seconds')
def hashbytes(b):return hashlib.sha256(b).hexdigest()
def digest(x):return hashbytes(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
def atomic(path,data):
 path.parent.mkdir(parents=True,exist_ok=True); temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');os.replace(temp,path)
def load(path,default):return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default
def urlok(u):
 try:return up.urlsplit(u).scheme=='https' and bool(up.urlsplit(u).hostname)
 except (TypeError,ValueError):return False
def dateiso(x):
 try:return dt.datetime.fromisoformat(x.replace('Z','+00:00')).date().isoformat()
 except (ValueError,AttributeError):
  try:return parsedate_to_datetime(x).date().isoformat()
  except (ValueError,TypeError,OverflowError):return ''
def shorten(s,n=400):return ' '.join(str(s or '').split())[:n]
def fetch(url):
 if not urlok(url):raise ValueError('HTTPS source required')
 req=ur.Request(url,headers={'User-Agent':'OklahomaAccountabilityMonitor/1.0','Accept':'*/*'})
 with ur.urlopen(req,timeout=20) as r:
  if not urlok(r.geturl()):raise ValueError('Unexpected redirect scheme')
  body=r.read(MAX+1)
 if len(body)>MAX:raise ValueError('Source exceeds download limit')
 return body

def save_raw(raw,suffix):
 RAW.mkdir(parents=True,exist_ok=True); h=hashbytes(raw); p=RAW/(h+suffix)
 if not p.exists():p.write_bytes(raw)
 return h

def item(key,title,url,date='',detail='',fields=None,publisher=''):
 if not key or not urlok(url):return None
 return {'key':str(key),'title':shorten(title,240),'url':url,'source_date':dateiso(date),'detail':shorten(detail,480),'fields':fields or {},'publisher':shorten(publisher,120)}

class Links(HTMLParser):
 def __init__(self,base):super().__init__();self.base=base;self.href=None;self.buf=[];self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a': self.href=dict(attrs).get('href');self.buf=[]
 def handle_data(self,data):
  if self.href:self.buf.append(data)
 def handle_endtag(self,tag):
  if tag=='a' and self.href:
   u=up.urljoin(self.base,self.href);label=shorten(' '.join(self.buf),200);self.href=None
   if urlok(u) and ('/nlic/' in up.urlsplit(u).path or up.urlsplit(u).path.lower().endswith('.pdf')) and label:self.links.append((u,label))

def parse_rss(b):
 root=ET.fromstring(b); channel=root.find('channel')
 if channel is None:raise ValueError('Unexpected RSS response')
 out=[]
 for x in channel.findall('item')[:60]:
  url=x.findtext('link',''); source=x.findtext('source',''); title=x.findtext('title',''); date=x.findtext('pubDate',''); key=x.findtext('guid','') or url
  out.append(item(key,title,url,date,'News search result. Open the attributed publisher; report is not independently verified.',publisher=source))
 return [x for x in out if x]

def collect(t,contact):
 kind=t['kind']; query=t.get('query','');url=t.get('url','')
 if kind=='rss':
  url='https://news.google.com/rss/search?'+up.urlencode({'q':query+' when:30d','hl':'en-US','gl':'US','ceid':'US:en'});b=fetch(url);h=save_raw(b,'.xml');return parse_rss(b),h
 if kind=='index':
  b=fetch(url);h=save_raw(b,'.html');parser=Links(url);parser.feed(b.decode('utf-8','replace'))
  if not parser.links:raise ValueError('No relevant document links parsed; possible page layout change')
  links=sorted(dict(parser.links).items()); return [item(u,label,u,detail='Listed in the state record directory. Listing detection is not proof of a new publication or an executed agreement.') for u,label in links],h
 if kind=='document':
  b=fetch(url)
  if not b.startswith(b'%PDF-'):raise ValueError('Expected PDF; received another response type')
  h=save_raw(b,'.pdf');return [item(url,t['label'],url,detail='Document bytes tracked; changed hash requires human comparison.',fields={'sha256':h})],h
 if kind=='sec' and not contact:raise RuntimeError('SEC_CONTACT not configured; provide a legitimate organization/contact email')
 # Reuse the actual earlier six search adapters. Bounded query results; not exhaustive.
 start=(dt.date.today()-dt.timedelta(days=180)).isoformat(); rows,raw=adapters.search(kind,query,t.get('mode','contracts'),start=start,contact=contact)
 h=save_raw(json.dumps(raw,ensure_ascii=False,sort_keys=True).encode(),'.json'); out=[]
 for a in rows:
  r=a['raw']; k=a['key']; u=a['url']; title=a['title']; date=a['date']; fields={}; detail=''
  if kind=='awards':
   fields={x:r.get(x) for x in ['Award ID','Recipient Name','Award Amount','Awarding Agency','Award Type','Start Date','End Date']};detail='Name-search result; award amount is not cash paid. Recipient and project attribution require review.'
  elif kind=='sec': fields={x:r.get(x) for x in ['form','accessionNumber','filingDate','primaryDocument']};detail='Filing metadata only. Read filing and exhibits before attributing financial or corporate changes.'
  elif kind=='gleif':
   at=r.get('attributes',{});ent=at.get('entity',{});fields={'LEI':at.get('lei') or k,'jurisdiction':ent.get('jurisdiction'),'registration_status':at.get('registration',{}).get('status')};detail='Legal identity record; not proof of ownership.'
  elif kind=='grants': fields={x:r.get(x) for x in ['number','agencyName','oppStatus','openDate','closeDate']};detail='Funding opportunity, not an award, obligation or payment.'
  elif kind=='register':fields={x:r.get(x) for x in ['document_number','type','publication_date']};detail='Federal notice or rule metadata. Read the document to establish scope and effect.'
  elif kind=='epa':fields={x:r.get(x) for x in ['REGISTRY_ID','FAC_CITY','FAC_STATE','FAC_CURR_COMPLIANCE_STATUS','FAC_TOTAL_PENALTIES','FAC_INSPECTION_COUNT']};detail='Facility name match only. ECHO compliance fields may concern non-nuclear programs and require independent review.'
  out.append(item(k,title,u,date,detail,fields))
 return [x for x in out if x],h

def initial():return {'schema':1,'items':{},'events':[],'sources':{},'last_run':None}
def ingest(state,t,rows,snapshot,now):
 stats=state['sources'].setdefault(t['id'],{});baseline=not stats.get('last_success');new=changed=0
 for row in {r['key']:r for r in rows}.values():
  key=t['id']+'|'+row['key']; old=state['items'].get(key);finger=digest({k:v for k,v in row.items() if k!='key'})
  if old and old['fingerprint']==finger:continue
  kind='Changed metadata / bytes' if old else ('Initial collection' if baseline else 'Newly observed record')
  event={'id':digest([key,finger,now])[:24],'source_id':t['id'],'source':t['label'],'category':t['category'],'topic':t['topic'],'observed_at':now,'change_type':kind,'review':'Unreviewed source lead','snapshot_sha256':snapshot,**{k:v for k,v in row.items() if k!='key'}}
  if old:event['previous']={k:old['record'][k] for k in ('title','url','source_date','fields','detail','publisher')};changed+=1
  else:new+=1
  state['items'][key]={'fingerprint':finger,'record':row,'last_changed':now};state['events'].append(event)
 stats.update(last_attempt=now,last_success=now,status='OK',count=len(rows),new=new,changed=changed,snapshot_sha256=snapshot,error='')
 return new,changed

def due(t,stats,now,force):
 if force or not stats.get('last_attempt'):return True
 try:return (dt.datetime.fromisoformat(now)-dt.datetime.fromisoformat(stats['last_attempt'])).total_seconds()>=t['minutes']*60
 except (ValueError,TypeError):return True

def publish(state,targets):
 # No raw article bodies, private contact details, or local review notes are published.
 rows=sorted(state['events'],key=lambda x:(x['observed_at'],x.get('source_date','')),reverse=True)
 sources=[{**{k:t[k] for k in ['id','label','category','topic','minutes']},**state['sources'].get(t['id'],{'status':'Not checked yet'})} for t in targets]
 atomic(FEED,{'schema':1,'generated_at':state['last_run'],'event_count':len(rows),'events':rows[:LIMIT],'sources':sources,'notice':'Automatically collected metadata, not verified findings. New means first observed; disappearance from search is not deletion.'})

def run(force=False,contact=None):
 targets=load(ROOT/'sources.json',[]);state=load(STATE,initial());contact=contact or os.environ.get('SEC_CONTACT','').strip(); n=0
 for t in targets:
  now=stamp();stats=state['sources'].get(t['id'],{})
  if not due(t,stats,now,force):continue
  n+=1
  try:
   rows,snapshot=collect(t,contact);a,b=ingest(state,t,rows,snapshot,now);print(t['id'],len(rows),'records',a,'new',b,'changed',flush=True)
  except Exception as exc:
   # Never erase prior successful snapshot or pretend a failure is an empty result.
   message=shorten(str(exc),200)
   if contact:message=message.replace(contact,'[contact redacted]')
   state['sources'].setdefault(t['id'],{}).update(last_attempt=now,status='Skipped' if t['kind']=='sec' and not contact else 'Error',error=message);print(t['id'],'not updated:',message,flush=True)
  atomic(STATE,state)
 # Bounded visible history; keep latest identity index and retain previous versions in git/local snapshots.
 state['events']=state['events'][-CAP:];state['last_run']=stamp();atomic(STATE,state);publish(state,targets);return n

def main():
 p=argparse.ArgumentParser();p.add_argument('--force',action='store_true');args=p.parse_args();run(args.force)
if __name__=='__main__':main()
