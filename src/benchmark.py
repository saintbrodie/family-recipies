from local import *
from contextlib import contextmanager
prompt="""Transcribe the central document in this image exactly as printed or handwritten, including titles, marginalia, amounts, fractions, abbreviations and spelling. Exclude adjacent cut-off documents. Ignore struck-through words entirely, without a label or placeholder. Read columns in order. One string per visible line in reading order. Use [?] for unreadable text. No commentary, no inferred steps. Reply as JSON with a lines array of strings. /no_think"""
spec=schema('lines',dict(type='array',items=dict(type='string')))
def input_image(i):
    p=Path('archive/previews')/(i+'.jpg')
    scope=cfg.get('review_scope',{}).get(i)
    if not scope:return p.read_bytes()
    buf=io.BytesIO()
    with Image.open(p) as im:
        im.crop((0,0,round(im.width*scope['right_edge']),im.height)).save(buf,'JPEG',quality=95)
    return buf.getvalue()
def sample(stats,stop):
    while not stop.is_set():
        vm=psutil.virtual_memory()
        stats['min_available']=min(stats['min_available'],vm.available)
        stats['peak_swap']=max(stats['peak_swap'],psutil.swap_memory().used)
        stop.wait(.25)
def benchmark(alias,photos,run_dir="benchmarks/runs"):
    probe=read(f'benchmarks/runs/{alias}-probe.json')
    if not probe.get('verified'): raise ValueError('Missing successful image probe')
    inst=probe['instance']
    current=next(m for m in lms('ps') if m['identifier']==inst['identifier'])
    for k in ['path','sizeBytes','format','contextLength','modelKey']:
        if current[k]!=inst[k]: raise ValueError('Changed model. Re-probe.')
    folder=Path.home()/'.lmstudio/models'/current['path']
    if not folder.is_dir():
        variant=next(v for group in lms("ls","--variants") for v in group["variants"] if v["sizeBytes"]==inst["sizeBytes"] and v["format"]==inst["format"])
        folder=folder.parent.parent/variant["indexedModelIdentifier"].split("@")[-1]
    if not folder.is_dir():raise ValueError("Model folder not found")
    fingerprint=digest([(p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in sorted(folder.glob('*')) if p.is_file()])
    engine=next(line.split()[0] for line in subprocess.check_output(["lms","runtime","ls"],text=True).splitlines() if "✓" in line and "MLX" in line)
    if expected := os.environ.get('RECIPE_VALIDATED_MODELS'):
        validated=json.loads(expected)[alias]
        if validated!=dict(model=inst['path'],fingerprint=fingerprint,engine=engine):
            raise ValueError(f'{alias} model files or runtime changed after validation')
    limit=int(os.environ.get('RECIPE_TOKEN_LIMIT','1800'))
    base=psutil.swap_memory().used
    for i in photos:
        if not (len(i)==4 and i.isascii() and i.isdigit()):raise ValueError(i)
        binary=input_image(i)
        args=dict(engine=engine,image=hashlib.sha256(binary).hexdigest(),model=inst['path'],fingerprint=fingerprint,ctx=inst['contextLength'],schema=spec,prompt=prompt,temperature=0,max_tokens=limit,reasoning=cfg.get('reasoning',{}).get(alias),adapter=sha('src/local.py'))
        key=digest(args)
        path=Path(f'cache/inference/{key}.json')
        if not path.exists():
            if psutil.virtual_memory().available<cfg['resources']['minimum_available_gib']*2**30 or psutil.swap_memory().used-base>cfg['resources']['swap_growth_limit_gib']*2**30:raise RuntimeError('Resource guard')
            stats=dict(start_available=psutil.virtual_memory().available,min_available=psutil.virtual_memory().available,start_swap=psutil.swap_memory().used,peak_swap=psutil.swap_memory().used)
            stop=threading.Event()
            t=threading.Thread(target=sample,args=(stats,stop),daemon=True);t.start()
            try:res=request(inst['identifier'],binary,prompt,None if probe.get('schema_error') else spec,limit)
            finally:stop.set();t.join()
            try:
                obj=json.loads(res['text']);jsonschema.validate(obj,spec);valid=any(line.strip() for line in obj['lines']) and res['finish']=='stop'
            except (TypeError,ValueError,jsonschema.ValidationError):valid=False
            result=dict(id=i,args=args,time=time.time(),stats=stats,schema_valid=valid,**res)
            save(path,result)
        result=read(path)
        save(f'{run_dir}/{alias}-{i}.json',dict(cache=key,**result))
        print(alias,i,round(result['seconds'],2),result['schema_valid'],len(result['text']),flush=True)
if __name__=='__main__':
    alias=sys.argv[1]
    if alias not in cfg['tasks']['transcribe']:raise ValueError(alias)
    benchmark(alias,sys.argv[2:] or ids,os.environ.get('RECIPE_RUN_DIR','benchmarks/runs'))
