from common import *
import base64,io,time,urllib.request,urllib.error,subprocess,sys,random,threading,psutil,jsonschema
from PIL import Image,ImageDraw,ImageFont
from urllib.parse import urlparse
def api(route,body=None):
    assert urlparse(cfg['endpoint']).hostname in ['127.0.0.1','localhost','::1']
    req=urllib.request.Request(cfg['endpoint']+route,data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=300) as f:return json.load(f)
    except urllib.error.HTTPError as e:raise RuntimeError(e.read().decode()[:800])
def lms(*args):return json.loads(subprocess.check_output(['lms',*args,'--json']))
def discover():
    record=dict(native=api('/api/v1/models')['models'],compatible=api('/v1/models')['data'],loaded=lms('ps'),disk=lms('ls'),variants=lms('ls','--variants'),time=time.time())
    for d in record['disk']:
        folder=Path.home()/'.lmstudio/models'/d['path']
        if folder.is_dir() and d['format']=='safetensors':
            index=folder/'model.safetensors.index.json'
            parts=set(read(index)['weight_map'].values()) if index.exists() else set()
            d['complete']=bool(parts) and all((folder/p).is_file() for p in parts)
            d['index_hash']=sha(index) if index.exists() else None
    save('benchmarks/inventory.json',record)
    return record
def request(model,binary,prompt,schema,limit=1800):
    uri='data:image/jpeg;base64,'+base64.b64encode(binary).decode()
    payload=dict(model=model,temperature=0,max_tokens=limit,messages=[{'role':'user','content':[{'type':'image_url','image_url':{'url':uri}},{'type':'text','text':prompt}]}])
    if (mode:=cfg.get("reasoning",{}).get(model.removeprefix("recipes-"))):payload["reasoning_effort"]=mode
    if model.removeprefix('recipes-') in cfg.get('prompt_json',[]):
        payload.pop('reasoning_effort',None)
        limit=max(limit,1200)
        payload['max_tokens']=limit
        schema=None
    if schema:payload['response_format']=dict(type='json_schema',json_schema=dict(name='reading',strict=True,schema=schema))
    t=time.monotonic()
    res=api('/v1/chat/completions',payload)
    elapsed=time.monotonic()-t
    choice=res['choices'][0]
    return dict(text=choice['message']['content'],finish=choice['finish_reason'],model=res['model'],usage=res.get('usage'),seconds=elapsed)
def schema(prop,typ):
    return dict(type='object',properties={prop:typ},required=[prop],additionalProperties=False)
def probe(alias):
    inventory=discover()
    instance=next(m for m in inventory['loaded'] if m['identifier']=='recipes-'+alias)
    assert instance['vision'] and instance['modelKey']==cfg['models'][alias] and instance['format']=='safetensors',instance
    out={'instance':instance,'tests':[],'time':time.time(),'structured_mode':'prompt' if alias in cfg.get('prompt_json',[]) else 'schema'}
    for j in range(2):
        code=str(random.randrange(100000,999999))
        im=Image.new('RGB',(610,210),'white')
        ImageDraw.Draw(im).text((35,26),code,font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',138),fill='black')
        buf=io.BytesIO();im.save(buf,'JPEG')
        prompt='Read the six digits in the image. Reply only with a JSON object containing one string field named code. /no_think'
        try:
            res=request(instance['identifier'],buf.getvalue(),prompt,schema('code',dict(type='string')),130)
        except RuntimeError as e:
            out['schema_error']=str(e)
            res=request(instance['identifier'],buf.getvalue(),prompt,None,130)
        try:valid=json.loads(res['text'].strip().removeprefix('```json').removesuffix('```').strip())=={'code':code}
        except Exception:valid=False
        out['tests'].append(dict(expected=code,correct=valid,**res))
        print(alias,code,res,flush=True)
        save(f'benchmarks/runs/{alias}-probe.json',out)
    out['verified']=all(t['correct'] for t in out['tests'])
    save(f'benchmarks/runs/{alias}-probe.json',out)
if __name__=='__main__':
    if len(sys.argv)==1:discover()
    else:probe(sys.argv[1])
