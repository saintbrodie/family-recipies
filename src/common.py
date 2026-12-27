from pathlib import Path
import json, os, hashlib, tempfile
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
def read(path):
    return json.loads(Path(path).read_text())
def save(path,obj):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
cfg=read('config/pilot.json')
ids=[f'{int(k):04d}' for k in cfg['rotations_ccw']]
def image(i):return Path(f'archive/cleaned/{i}.jpg')
