from common import *
import re,time,math
def critical(s):
    return s['kind']=='ingredient' or bool(re.search(r'[\d¼½¾⅛⅜⅝⅞⅓⅔°]|\b(cups?|tablespoons?|teaspoons?|minutes?|hours?|overnight|degrees?|ounce[s]?|pounds?|boil|bake|until|simmer|heat|tsp|tbsp)\b',s['text'],re.I))
def draft():
    transforms=read('archive/transforms.json')
    pages={}
    for line in Path('benchmarks/references/visual.txt').read_text().splitlines():
        if not line:continue
        if line.startswith('@'):
            i=line[1:5];title,kind,note=line[6:].split('|')
            page=pages[i]=dict(id=i,title=title,kind=kind,hint=note,comment='',segments=[],revision=0,approved=False,source=transforms[i],reader='Codex visual reading • pilot v1',split='holdout' if i in cfg['holdout'] else 'development')
            continue
        k,coords,text=line.split(' ',2)
        y1,y2,x1,x2=(list(map(float,coords.split(',')))+[1,99])[:4]
        seg=dict(id=f"{i}-{len(page['segments'])+1:02d}",kind=dict(i='ingredient',n='note',s='instruction',t='title')[k[0]],box=[round(v/100,5) for v in [x1,y1,x2-x1,y2-y1]],text=text,flagged=k.endswith('?'),checked=False)
        seg['critical']=critical(seg);page['segments'].append(seg)
    assert list(pages)==ids
    for i,p in pages.items():
        path=Path(f'benchmarks/references/{i}.json')
        if path.exists() and read(path)!=p and history(i): raise ValueError('Review exists. Keep original reference '+i)
        save(path,p)
    print(len(pages),sum(len(p['segments']) for p in pages.values()),'segments')
def review_ids():
    # Keep the benchmark split fixed when later review drafts are added.
    added=sorted(p.stem for p in Path('benchmarks/references').glob('*.json')
                 if re.fullmatch('[0-9]{4}',p.stem) and p.stem not in ids)
    return [*ids,*added]
def history(i):return sorted(Path('data/corrections',i).glob('*.json'))
def scoped(page):
    i=page['id']
    scope=cfg.get('review_scope',{}).get(i)
    if scope:
        first,last=scope['exclude_segments']
        excluded={f'{i}-{n:02d}' for n in range(first,last+1)}
        page['segments']=[s for s in page['segments'] if s['id'] not in excluded]
        page['hint']=scope['hint']
    return page
def original(i):return scoped(read(f'benchmarks/references/{i}.json'))
# Preserve every raw reading and correction. Apply this convention only on read.
STRIKE=re.compile(r'(?:\[\s*crossed[\s‐‑–-]+out(?:\s*:[^\]]*)?\s*\]|\(\s*crossed[\s‐‑–-]+out(?:\s*:[^)]*)?\s*\))',re.I)
def clean_text(text):
    if not STRIKE.search(text):return text
    return re.sub(r' +([.,!?])',r'\1',re.sub(r' *'+STRIKE.pattern+r' *',' ',text,flags=re.I).strip())
def reading_copy(page):
    kept=[]
    for s in page['segments']:
        cleaned=clean_text(s['text'])
        if not cleaned and STRIKE.search(s['text']):continue
        kept.append(dict(s,text=cleaned))
    hint=page['hint']
    if 'crossed-out' in hint.lower():
        hint={'0382':'Another copy in photo 0609 continues the directions.','0398':'The fruitcake instructions continue here.'}.get(page['id'],'')
    return dict(page,segments=kept,hint=hint)
def latest(i):
    files=history(i)
    return reading_copy(scoped(read(files[-1])) if files else original(i))
def validate(page,old):
    if page['revision']!=old['revision']:raise FileExistsError('Updated in another tab. Reload before editing.')
    for field in ['id','source','reader','split','kind','hint']:
        if page[field]!=old[field]:raise ValueError('Source data cannot be changed')
    if not isinstance(page['title'],str) or not page['title'].strip() or not isinstance(page['comment'],str):raise ValueError('Enter a title')
    if not isinstance(page['approved'],bool) or not 1<=len(page['segments'])<=300:raise ValueError('Invalid page')
    seen=set()
    for s in page['segments']:
        if not re.fullmatch(r'[\w-]{1,64}',s['id']) or s['id'] in seen:raise ValueError('Invalid segment')
        seen.add(s['id'])
        if s['kind'] not in ['ingredient','instruction','title','note'] or not isinstance(s['text'],str):raise ValueError('Invalid line')
        x,y,w,h=s['box']
        if not (0<=x<x+w<=1.000001 and 0<=y<y+h<=1.000001):raise ValueError('Invalid region')
        if type(s['checked'])!=bool or type(s['flagged'])!=bool:raise ValueError('Invalid check')
        s['critical']=critical(s)
        if page['approved'] and (s['flagged'] or not s['text'].strip() or (s['critical'] and not s['checked'])):raise ValueError('Check outstanding source readings before approval.')
def commit(page):
    i=page['id'];old=latest(i)
    validate(page,old)
    page['revision']+=1
    page['saved_at']=time.time()
    save(f"data/corrections/{i}/{page['revision']:06}.json",page)
    return page
if __name__=='__main__':draft()
