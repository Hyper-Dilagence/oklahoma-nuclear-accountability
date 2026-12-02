"""Apply verified hosting coordinates to a staging copy only. Never modifies reviewed datasets."""
import argparse, html, re, json, shutil, urllib.parse
from pathlib import Path

def coordinates(base,repo):
 u=urllib.parse.urlsplit(base)
 if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or any(c in base for c in '\r\n<>"\' '):raise ValueError('Use an actual HTTPS Pages base URL')
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+',repo):raise ValueError('Expected owner/repository')
 return base.rstrip('/')+'/', 'https://github.com/'+repo+'/issues/new?template=correction.md'

def stage(root,dest,base,repo,issues_enabled):
 base,issue=coordinates(base,repo)
 if dest.exists():raise ValueError('Staging destination must not already exist')
 shutil.copytree(root/'site',dest)
 p=dest/'index.html';s=p.read_text(encoding='utf-8')
 tags={'og:url':base,'og:image':base+'social-preview.png','og:image:width':'1200','og:image:height':'630','og:image:alt':'Oklahoma Nuclear Accountability — Understand the proposal. Follow the evidence.','twitter:card':'summary_large_image'}
 head='\n'.join('<meta '+('name' if k.startswith('twitter:') else 'property')+'="'+k+'" content="'+html.escape(v,quote=True)+'">' for k,v in tags.items())+'\n<link rel="canonical" href="'+html.escape(base,quote=True)+'">'
 s=s.replace('<!--HOST_METADATA-->','<!--HOST_METADATA-->\n'+head,1)
 s=s.replace('<!--HOST_CONTACT-->','<!--HOST_CONTACT-->'+('<p><a href="'+html.escape(issue,quote=True)+'" target="_blank" rel="noopener noreferrer">Submit a public correction request on GitHub ↗</a> (GitHub sign-in may be required.)</p>' if issues_enabled else '<p>The public correction channel is not enabled. A draft can still be copied below.</p>'),1)
 p.write_text(s,encoding='utf-8')
 return base
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--base-url',required=True);p.add_argument('--repository',required=True);p.add_argument('--issues-enabled',choices=['true','false'],default='false');p.add_argument('--output',required=True);a=p.parse_args();print('Staged',stage(Path(__file__).resolve().parent,Path(a.output),a.base_url,a.repository,a.issues_enabled=='true'))
