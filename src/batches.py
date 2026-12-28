"""Check incoming JPEG and MPO originals without replacing the inventory or pilot."""
import argparse, re
from PIL import Image
from references import Path, read, save, sha, latest, validate, digest

def scan(register=False):
    catalog=Path('archive/inventory.json')
    inventory=read(catalog)
    paths={r['file'] for r in inventory}
    if len(paths)!=len(inventory):raise ValueError('Duplicate original path')
    hashes={r['sha256']:r['file'] for r in inventory}
    for row in inventory:
        p=Path(row['file'])
        if p.is_symlink() or not p.is_file() or sha(p)!=row['sha256']:
            raise ValueError('Original missing or changed: '+str(p))
    additions=[]
    for p in sorted(Path('photos').iterdir()):
        if p.name.startswith('.') or str(p) in paths:continue
        if not re.fullmatch(r'IMG_[0-9]{4}\.JPG',p.name) or p.is_symlink() or not p.is_file():
            raise ValueError(f'Expected a new IMG_####.JPG file, found {p}')
        fingerprint=sha(p)
        if fingerprint in hashes:raise ValueError(f'{p} duplicates {hashes[fingerprint]}')
        with Image.open(p) as im:
            if im.format not in ('JPEG','MPO'):raise ValueError('Expected JPEG or MPO: '+str(p))
            im.load()
            row=dict(file=str(p),sha256=fingerprint,size=im.size,
                     orientation=im.getexif().get(274),bytes=p.stat().st_size)
            if im.format=='MPO':
                row.update(format='MPO',frames=im.n_frames,ocr_frame=0)
                for frame in range(1, im.n_frames):
                    im.seek(frame)
                    im.load()
            additions.append(row)
        hashes[fingerprint]=str(p)
    if register and additions:save(catalog,inventory+additions)
    return additions

def freeze(keys):
    if len(set(keys))!=len(keys) or not keys:raise ValueError('Specify distinct review IDs')
    registered={r['file']:r['sha256'] for r in read('archive/inventory.json')}
    snapshot=[]
    for k in keys:
        if not re.fullmatch('[0-9]{4}',k):raise ValueError(k)
        page=latest(k)
        if page['id']!=k or not page['approved']:raise ValueError('Review incomplete: '+k)
        validate(page,page.copy())
        source=page['source']
        filename=f'photos/IMG_{k}.JPG'
        if source['file']!=filename or registered.get(filename)!=source['source_sha256'] or sha(filename)!=source['source_sha256']:
            raise ValueError('Original mismatch: '+k)
        if sha(f'archive/cleaned/{k}.jpg')!=source['sha256']:raise ValueError('Image mismatch: '+k)
        snapshot.append(page)
    key=digest(snapshot)[:16]
    path=Path(f'benchmarks/frozen/{key}.json')
    if not path.exists():save(path,snapshot)
    elif read(path)!=snapshot:raise ValueError('Conflicting snapshot')
    return key

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument('--register',action='store_true',help='Add verified new original files to the inventory')
    actions.add_argument('--freeze',nargs='+',metavar='ID',help='Freeze approved page IDs for a new batch')
    args=parser.parse_args()
    if args.freeze:print('Reference',freeze(args.freeze))
    else:
        incoming=scan(args.register)
        print(len(incoming),'new originals registered' if args.register else 'new originals found, no changes made')
        for r in incoming:print(r['file'])
