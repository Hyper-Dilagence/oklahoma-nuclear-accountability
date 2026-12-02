"""Read-only validation of the local package or an explicitly supplied hosted atlas."""
import argparse, datetime as dt, hashlib, json, re, sys, urllib.parse, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
MAX=8*1024*1024
PUBLIC={'index.html','updates.json','social-preview.png'}
REQUIRED={'data','guideData','answerData','networkData','factcheckData'}

def digest(b):return hashlib.sha256(b).hexdigest()
def need(value,message):
 if not value:raise ValueError(message)
def blocks(html):
 return {k:re.search(r'<script\b[^>]*\bid=["\']'+re.escape(k)+r'["\'][^>]*>(.*?)</script>',html,re.S).group(1) for k in REQUIRED}
def feed_check(data,targets):
 need(data.get('schema')==1,'Unsupported feed schema')
 events=data.get('events');sources=data.get('sources');need(isinstance(events,list) and isinstance(sources,list),'Missing event/source lists')
 ids=[x['id'] for x in sources];need(len(ids)==len(set(ids)) and set(ids)==set(targets),'Source inventory mismatch')
 need(len(events)<=300 and data.get('event_count',-1)>=len(events),'Invalid event count')
 need(len({x['id'] for x in events})==len(events),'Duplicate event IDs')
 for e in events:
  need(e.get('source_id') in ids,'Unknown event source');need(e.get('review')=='Unreviewed source lead','Unreviewed lead mislabeled')
  u=urllib.parse.urlsplit(e.get('url',''));need(u.scheme=='https' and u.hostname,'Unsafe source link')
  need(bool(re.fullmatch(r'[a-f0-9]{64}',e.get('snapshot_sha256',''))),'Invalid snapshot digest')
 for s in sources:need(s.get('status') in ('OK','Error','Skipped','Not checked yet'),'Invalid monitor status')
 return {'published_events':len(events),'generated_at':data.get('generated_at'),'healthy':sum(x.get('status')=='OK' for x in sources),'errors':sum(x.get('status')=='Error' for x in sources),'skipped':sum(x.get('status')=='Skipped' for x in sources),'not_checked':sum(x.get('status')=='Not checked yet' for x in sources),'targets':len(sources)}
def read_remote(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AtlasDeploymentCheck/1.0'}),timeout=20) as r:
  need(urllib.parse.urlsplit(r.geturl()).scheme=='https','Non-HTTPS redirect'); b=r.read(MAX+1)
 need(len(b)<=MAX,'Response exceeds limit');return b

def check(root=ROOT,url=None):
 targets=json.loads((root/'sources.json').read_text());ids=[x['id'] for x in targets];need(len(ids)==len(set(ids)),'Duplicate target IDs');need(all(x['minutes']>=30 for x in targets),'Invalid schedule')
 expected=json.loads((root/'verified_payload_hashes.json').read_text())
 if url:
  u=urllib.parse.urlsplit(url);need(u.scheme=='https' and u.hostname and not u.username and not u.password,'Use an HTTPS public site URL');base=url.rstrip('/')+'/'
  html=read_remote(urllib.parse.urljoin(base,'index.html'));feed=read_remote(urllib.parse.urljoin(base,'updates.json'));image=read_remote(urllib.parse.urljoin(base,'social-preview.png'))
 else:
  site=root/'site';need(all(p.is_file() and not p.is_symlink() for p in site.iterdir()),'Unexpected subdirectory or symlink in public site');need({p.name for p in site.iterdir()}==PUBLIC,'Unexpected public file: review before deploying');html=(site/'index.html').read_bytes();feed=(site/'updates.json').read_bytes();image=(site/'social-preview.png').read_bytes()
 need(image.startswith(b'\x89PNG\r\n\x1a\n') and image[16:24]==(1200).to_bytes(4,'big')+(630).to_bytes(4,'big'),'Invalid social preview image')
 found={k:digest(v.encode('utf-8')) for k,v in blocks(html.decode('utf-8')).items()};need(found==expected,'Reviewed payload changed; intentional edits require a new baseline review')
 return feed_check(json.loads(feed),ids)

def main():
 p=argparse.ArgumentParser();p.add_argument('--url',help='Check deployed HTTPS website (read only)');p.add_argument('--summary');a=p.parse_args()
 try:result=check(url=a.url)
 except Exception as e:print('CHECK FAILED:',e,file=sys.stderr);return 1
 print(json.dumps(result,indent=2));print('Public payload and feed validation passed. This is not a live verification of claims.')
 if a.summary:
  with open(a.summary,'a',encoding='utf-8') as f:
   f.write('\n## Atlas source collection status\n\n'+ '\n'.join(f'- {k.replace("_"," ").capitalize()}: {v}' for k,v in result.items())+'\n\nCollected leads are not verified findings. Zero successful sources means collection is unavailable, not that there are no developments.\n')
 return 0
if __name__=='__main__':sys.exit(main())
