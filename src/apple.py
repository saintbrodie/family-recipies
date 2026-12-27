from common import *
import subprocess
res=subprocess.run(['cache/vision',*[str(image(i)) for i in ids if not Path(f"cache/ocr/{i}.json").exists() or read(f"cache/ocr/{i}.json")["image_hash"]!=sha(image(i))]],text=True,capture_output=True,check=True)
print(res.stderr)
for line in res.stdout.splitlines():
    o=json.loads(line);i=o['id'];o['image_hash']=sha(image(i));save(f"cache/ocr/{i}.json",o)
    print(i,len(o['lines']),round(o['seconds'],2))
