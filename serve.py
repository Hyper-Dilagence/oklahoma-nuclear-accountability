"""Local read-only site, with optional recurring collection while this process is running."""
import argparse, functools, http.server, threading, time, webbrowser
from pathlib import Path
import update_feed
class Handler(http.server.SimpleHTTPRequestHandler):
 def end_headers(self):
  self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');super().end_headers()
def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--offline',action='store_true');p.add_argument('--no-browser',action='store_true');a=p.parse_args();root=Path(__file__).resolve().parent
 handler=functools.partial(Handler,directory=str(root/'site'));server=http.server.ThreadingHTTPServer(('127.0.0.1',a.port),handler)
 if not a.offline:
  def work():
   while True:
    try:update_feed.run()
    except Exception as e:print('Collector failure:',str(e)[:200],flush=True)
    time.sleep(60)
  threading.Thread(target=work,daemon=True).start()
 url=f'http://127.0.0.1:{server.server_port}/';print('Open',url,'| Ctrl+C to stop.',flush=True)
 if not a.no_browser:threading.Timer(.5,lambda:webbrowser.open(url)).start()
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
