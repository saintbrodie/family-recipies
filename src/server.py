from references import *
import argparse, secrets, threading, mimetypes
import feedback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

TRIAGE_FILE = Path('data/production/triage.json')

def load_triage():
    return read(TRIAGE_FILE) if TRIAGE_FILE.is_file() else None

def validate_quick_review(page, triage):
    version = page.get('quick_review')
    if version is None:
        return
    if not triage or version != triage['version']:
        raise ValueError('Reload to get the current quick review list')
    entry = triage['entries'].get(page['id'])
    if not entry or page['id'] not in triage['starter']:
        raise ValueError('This photo is outside the quick review list')
    selected = {c['line'] for c in entry['checks']}
    if any(s['id'] in selected and (not s['checked'] or s['flagged']) for s in page['segments']):
        raise ValueError('Verify the selected lines before finishing the quick check')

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
        url=urlsplit(self.path)
        path=url.path
        if path=='/api/pages':
            return self.reply(dict(pages=[latest(i) for i in review_ids()],token=token,triage=load_triage()))
        if path=='/family/api/feedback':
            return self.reply(feedback.load())
        if path in ['/','/app.js','/style.css']:
            p=Path('review')/('index.html' if path=='/' else path[1:])
        elif path in ('/family','/family/'):
            self.send_response(302)
            self.send_header('Location','/family/index.html')
            self.end_headers()
            return
        elif re.fullmatch(
            r'/family/(?:(?:index|Fairmont|Authors|Story)\.html|recipes/[a-z0-9-]+(?:\.html)?|'
            r'assets/(?:[a-z0-9-]+\.jpg|recipe-box-hero\.webp|kitchen(?:-[a-f0-9]{12})?\.css|'
            r'(?:catalog|recipe|feedback|featured|cards)(?:-[a-f0-9]{12})?\.js))',path
        ):
            root=Path('exports/private').resolve()
            if path.startswith('/family/recipes/'):
                slug=path.rsplit('/',1)[1].removesuffix('.html')
                alias=feedback.recipe_aliases().get(slug)
                if alias:
                    target=f'/family/recipes/{alias}.html'
                    self.send_response(302)
                    self.send_header('Location',target+('?' + url.query if url.query else ''))
                    self.end_headers()
                    return
                if not path.endswith('.html'):
                    path+='.html'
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
            with lock:
                validate_quick_review(p, load_triage())
                result=commit(p)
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
    print(f'Review at http://127.0.0.1:{port}/ · Family reader at http://127.0.0.1:{port}/family/',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Review).serve_forever()
