"""Complete the specific interrupted MLX model, leaving existing files untouched."""
import hashlib, json, subprocess
from pathlib import Path
repo='lmstudio-community/Qwen4-35B-A3B-MLX-6bit'
revision='dfa8277d25d54c21478c56b30eb0a84b2d77ff9a'
root=Path.home()/'.lmstudio/models'/repo
assert root.is_dir()
info=json.loads(subprocess.check_output(['curl','-fsSL',f'https://huggingface.co/api/models/{repo}?blobs=true']))
if info['sha']!=revision: raise ValueError('Upstream revision changed')
for file in info['siblings']:
    name=file['rfilename']
    if '/' in name or not name.endswith(('.safetensors','.json','.jinja','.txt')): continue
    path=root/name
    expected=file.get('lfs',{}).get('sha256')
    tmp=path.with_suffix(path.suffix+'.partial')
    if not path.exists() and (not tmp.exists() or tmp.stat().st_size<file['size']):
        print('Resuming',name,flush=True)
        subprocess.run(['curl','--retry','4','--retry-delay','3','-fsSL','-C','-','-o',tmp,f'https://huggingface.co/{repo}/resolve/{revision}/{name}'],check=True)
    check=path if path.exists() else tmp
    if check.stat().st_size!=file['size']: raise ValueError(name)
    with check.open('rb') as stream:
        if expected:
            if hashlib.file_digest(stream,'sha256').hexdigest()!=expected: raise ValueError(name)
        elif hashlib.sha1(f"blob {file['size']}\0".encode()+stream.read()).hexdigest()!=file['blobId']: raise ValueError(name)
    if check==tmp: tmp.rename(path)
    print('Verified',name,flush=True)
