from references import *
import argparse, secrets, threading, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import feedback
token=secrets.token_urlsafe(24)
lock=threading.Lock()
class Review(BaseHTTPRequestHandler):
    def reply(self,data,status=200,mime='application/json'):
        if mime=='application/json':data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers();self.wfile.write(data)
    def allowed(self):
        return self.headers.get('Host') in [f'{h}:{self.server.server_port}' for h in ('localhost','127.0.0.1')]
    def do_GET(self):
        if not self.allowed():return self.send_error(403)
        path=urlsplit(self.path).path
        if path=='/api/pages':
            return self.reply(dict(pages=[latest(i) for i in review_ids()],token=token))
        if path=='/family/api/feedback':
            return self.reply(feedback.load())
        if path in ['/','/app.js','/style.css']:
            p=Path('review')/('index.html' if path=='/' else path[1:])
        elif path in ('/family','/family/'):
            self.send_response(302)
            self.send_header('Location','/family/Fairmont.html')
            self.end_headers()
            return
        elif re.fullmatch(r'/family/(?:(?:Fairmont|Authors|Story)\.html|recipes/[a-z0-9-]+\.html|assets/(?:[a-z0-9-]+\.jpg|kitchen\.css|(?:catalog|recipe|feedback)\.js))',path):
            root=Path('exports/private').resolve()
            p=(root/path.removeprefix('/family/')).resolve()
            if not p.is_relative_to(root):return self.send_error(404)
        elif re.fullmatch(r'/photos/IMG_\d{4}\.JPG',path):
            p=Path(path[1:])
        elif (m:=re.fullmatch(r'/(clean|source|thumb)/(\d{4})\.jpg',path)) and m[2] in review_ids():
            p={'clean':image(m[2]),'source':Path(f'cache/source/{m[2]}.jpg'),'thumb':Path(f'archive/previews/{m[2]}.jpg')}[m[1]]
        else:return self.send_error(404)
        if not p.is_file():return self.send_error(404)
        self.reply(p.read_bytes(),mime=mimetypes.guess_type(str(p))[0])
    def do_POST(self):
        if self.path=='/family/api/feedback':
            return self.save_feedback()
        if not self.allowed() or self.path!='/api/save' or self.headers.get('X-Review-Token')!=token:return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<500000:raise ValueError('Unexpected request length')
            p=json.loads(self.rfile.read(size))
            if p['id'] not in review_ids():raise ValueError('Invalid id')
            with lock:result=commit(p)
            self.reply({'revision':result['revision']})
        except FileExistsError as e:self.reply(dict(error=str(e)),409)
        except (ValueError,TypeError,KeyError,IndexError) as e:self.reply(dict(error=str(e)),400)
    def save_feedback(self):
        if (not self.allowed() or self.headers.get('X-Family-Feedback')!='1'
                or self.headers.get('Origin')!=f'http://{self.headers.get("Host")}'):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<1_100_000:raise ValueError('Unexpected revision note size.')
            change=json.loads(self.rfile.read(size))
            with lock:
                state=feedback.update(change)
            return self.reply(state)
        except (ValueError,TypeError,KeyError) as e:
            return self.reply(dict(error=str(e)),400)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    port=parser.parse_args().port
    print(f'Review at http://127.0.0.1:{port}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Review).serve_forever()
