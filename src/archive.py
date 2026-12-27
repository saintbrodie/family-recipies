"""Local portable snapshot. Restore only to an unused directory."""
from references import *
import argparse,zipfile,shutil,datetime
from PIL import Image
from pathlib import PurePosixPath
def audit():
    inventory=read('archive/inventory.json')
    paths={p['file'] for p in inventory}
    if {str(p) for p in Path('photos').glob('*.JPG')}!=paths or len(paths)!=len(inventory):raise ValueError('Inventory mismatch')
    for row in inventory:
        if sha(row['file'])!=row['sha256']:raise ValueError('Changed original '+row['file'])
    for i in review_ids():
        p=latest(i)
        validate(p,p.copy())
        if sha(image(i))!=p['source']['sha256'] or sha(p['source']['file'])!=p['source']['source_sha256']:raise ValueError('Source mismatch '+i)
        if read(f'cache/ocr/{i}.json')['image_hash']!=sha(image(i)):raise ValueError('Stale OCR '+i)
        for path in [image(i),f'archive/previews/{i}.jpg',f'cache/source/{i}.jpg']:
            with Image.open(path) as im:
                if im.getexif().get(34853):raise ValueError('GPS metadata in derivative')
                im.verify()
    print(len(paths),'intact originals;',len(set(r['sha256'] for r in inventory)),'distinct;',len(review_ids()),'review pages')
def files():
    for d in ['photos','archive','config','src','review','data','benchmarks','tests','cache/ocr','cache/source','cache/inference']:
        for p in sorted(Path(d).rglob('*')):
            if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts and not p.name.startswith('.'):yield p
    for p in map(Path,['README.md','requirements.txt','Review Recipes.command','.gitignore']):
        if p.is_file():yield p
def backup(dest):
    dest=Path(dest);dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():raise FileExistsError(dest)
    temp=dest.with_suffix('.partial')
    checks={}
    with temp.open('xb') as out:
        os.chmod(temp,0o600)
        with zipfile.ZipFile(out,'w',allowZip64=True) as z:
            for p in files():
                if p.resolve()==temp.resolve():continue
                checks[str(p)]=sha(p);z.write(p,str(p))
            z.writestr('manifest.json',json.dumps(checks,sort_keys=True))
    check(temp)
    temp.rename(dest)
    save(str(dest)+'.sha256.json',{'sha256':sha(dest)})
    print('Snapshot:',dest)
def check(path,restore=None):
    path=Path(path);side=Path(str(path)+'.sha256.json')
    if side.exists() and read(side)['sha256']!=sha(path):raise ValueError('Snapshot checksum mismatch')
    if restore is not None:
        restore=Path(restore);restore.mkdir(parents=True,exist_ok=False,mode=0o700)
    with zipfile.ZipFile(path) as z:
        checks=json.loads(z.read('manifest.json'))
        if sorted(z.namelist())!=sorted([*checks,'manifest.json']):raise ValueError('Unexpected archive contents')
        for name,expected in checks.items():
            n=PurePosixPath(name)
            if n.is_absolute() or '..' in n.parts or str(n)!=name or '\\' in name:raise ValueError(name)
            with z.open(name) as f:
                if restore is not None:
                    target=restore/name;target.parent.mkdir(exist_ok=True,parents=True)
                    with target.open('xb') as g:shutil.copyfileobj(f,g)
                    if name=='Review Recipes.command':target.chmod(0o700)
                    actual=sha(target)
                else:actual=hashlib.file_digest(f,'sha256').hexdigest()
            if actual!=expected:raise ValueError('Checksum mismatch '+name)
    print('Verified',len(checks),'snapshot files')
def export(private=True):
    if private:
        save('exports/private/pages.json',[latest(i) for i in review_ids()])
    else:
        # Only editorially selected text. Never emit a photo, credit, private note or path.
        public=[]
        for entry in read('config/release.json'):
            p=latest(entry['page'])
            if not p['approved'] or p['revision']!=entry['revision']:raise ValueError('Review release revision')
            lookup={s['id']:s for s in p['segments']}
            lines=[lookup[k] for k in entry['lines']]
            if any(s['kind'] not in ['ingredient','instruction'] or s['flagged'] or (critical(s) and not s['checked']) or '[' in s['text'] for s in lines):raise ValueError('Unresolved or private passage')
            public.append(dict(title=entry['public_title'],lines=[dict(kind=s['kind'],text=s['text']) for s in lines]))
        save('exports/publishable/recipes.json',public)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['audit','backup','verify','restore','private','publishable'])
    parser.add_argument('path',nargs='?');parser.add_argument('dest',nargs='?')
    a=parser.parse_args()
    if a.action=='audit':audit()
    if a.action=='backup':
        audit();backup(a.path or 'backups/pilot-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.zip')
    if a.action=='verify':check(a.path)
    if a.action=='restore':
        if not a.dest:parser.error('restore requires a new directory')
        check(a.path,a.dest)
    if a.action in ['private','publishable']:export(a.action=='private')
