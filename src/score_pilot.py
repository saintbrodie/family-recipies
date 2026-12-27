"""Descriptive frozen-sample comparison. Phrase checks intentionally require nearby context."""
import json, re
from references import read, cfg, original, reading_copy, digest, save, clean_text

def normalize(text):
    text=clean_text(text).casefold().replace('⁄','/')
    for symbol,value in zip('¼½¾⅓⅔⅛⅜⅝⅞','1/4 1/2 3/4 1/3 2/3 1/8 3/8 5/8 7/8'.split()):
        text=text.replace(symbol,' '+value)
    return ' '.join(text.split())

def distance(a,b):
    if a==b:return 0
    row=list(range(len(b)+1))
    for i,c in enumerate(a,1):
        nextrow=[i]
        for j,d in enumerate(b,1):
            nextrow.append(min(nextrow[-1]+1,row[j]+1,row[j-1]+(c!=d)))
        row=nextrow
    return row[-1]

def amounts(text):
    text=re.sub(r'(?<=\d)(?=[a-z])',' ',text)
    text=re.sub(r'\b(?:tablespoons?|tbsp|tbl)\b','tbsp',text)
    text=re.sub(r'\b(?:teaspoons?|tsp)\b','tsp',text)
    text=re.sub(r'\bcups\b','cup',text)
    return re.sub(r'[^a-z0-9/]+',' ',text).strip()

def segment_phrases(page):
    # Selected measured ingredients on the three trial photos that have ingredient lists.
    # For the two-column print sample use a short anchor so quantities can be checked
    # even when the scanner interleaves columns. Full-text scores still count that error.
    for s in page['segments']:
        if s['kind']!='ingredient':continue
        t=amounts(normalize(s['text']))
        if s['id']=='0535-06':
            yield s['id'],'1/3 cup butter'
            yield s['id'],'3 tbsp melted'
        elif s['id']=='0385-02':yield s['id'],'1 lb lasagna noodles'
        elif s['id']=='0385-03':yield s['id'],'2 15 oz containers'
        elif s['id']=='0385-06':yield s['id'],'1/2 cup frigo grated'
        elif s['id']=='0385-10':yield s['id'],'8 oz frigo shredded provolone'
        elif s['id']=='0385-11':yield s['id'],'8 oz frigo or frigo truly lite shredded mozzarella'
        elif re.match('[0-9]',t):yield s['id'],t

def present(haystack,phrase):
    # Do not match a bare fraction inside a mixed number.
    for m in re.finditer(r'(?<!\S)'+re.escape(phrase)+r'(?!\S)',haystack):
        if '/' in phrase.split()[0] and re.search(r'\d $',haystack[:m.start()]):continue
        return True
    return False

def score():
    key=read('data/kitchen.json')['reference']
    raw=read(f'benchmarks/frozen/{key}.json')
    if digest(raw)[:16]!=key or not all(p['approved'] for p in raw):raise ValueError('Invalid reference')
    data={}
    for p in raw:
        i=p['id']
        if i not in cfg['trial']:continue
        page=reading_copy(p)
        reference=normalize(' '.join(s['text'] for s in page['segments']))
        options={'Apple Vision':[s['text'] for s in read(f'cache/ocr/{i}.json')['lines']]}
        for alias in cfg['tasks']['transcribe']:
            rec=read(f'benchmarks/runs/{alias}-{i}.json')
            if not rec['schema_valid']:raise ValueError('Invalid trial '+alias+' '+i)
            options[cfg['models'][alias]]=json.loads(rec['text'])['lines']
        options['Codex draft (assisted)']=[s['text'] for s in reading_copy(original(i))['segments']]
        phrases=list(segment_phrases(page))
        if not all(present(amounts(reference),v) for _,v in phrases):raise ValueError(phrases)
        for alias,lines in options.items():
            text=normalize(' '.join(lines))
            checks=[dict(segment=seg,phrase=v,fraction='/' in v,matched=present(amounts(text),v)) for seg,v in phrases]
            data.setdefault(alias,{})[i]=dict(chars=len(reference),words=len(reference.split()),char_edits=distance(reference,text),
                                            word_edits=distance(reference.split(),text.split()),checks=checks)
    if any(set(d)!=set(cfg['trial']) for d in data.values()):raise ValueError('Missing trial')
    save('benchmarks/review-comparison.json',dict(reference=key,results=data))
    rows=[]
    for alias,photos in data.items():
        def total(k):return sum(r[k] for r in photos.values())
        checks=[c for r in photos.values() for c in r['checks']]
        frac=[c for c in checks if c['fraction']]
        def rate(checks):return f"{sum(c['matched'] for c in checks)}/{len(checks)}"
        rows.append(f"| {alias} | {total('char_edits')/total('chars'):.1%} | {total('word_edits')/total('words'):.1%} | {rate(checks)} | {rate(frac)} |")
    return '\n'.join(rows)
if __name__=='__main__':print(score())
