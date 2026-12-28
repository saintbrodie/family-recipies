"""Private catalog, with separate recipe credits and writing attributions."""
from pathlib import Path
from html import escape as h
from urllib.parse import urlencode
from collections import defaultdict
from hashlib import sha256
import json, re, io, os, tempfile
from PIL import Image
from common import read

ROLES={'credited':'Recipe by','named':'Named on source','printed':'Printed by','writer':'Written by'}
SITE_NAME='The Cards We Keep'
def attribute(book,pages):
    directory=read('data/people.json')
    people=directory['people']
    docs=book['recipes']+book['ephemera']
    slugs={d['id'] for d in docs}
    if len(slugs)!=len(docs) or any(not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*',s) for s in [*slugs,*people]):
        raise ValueError('Use unique URL-safe document and person IDs')
    connections=dict(directory['connections'])
    aliases=book.get('aliases',{})
    if 'production-drafts' in book.get('batches',{}):
        for k,v in directory.get('production_connections',{}).items():
            connections[aliases.get(k,k)]=v
    if set(connections)-slugs or set(directory['writers'])-pages.keys():
        raise ValueError('Unknown recipe or source in the directory')
    for doc in docs:
        doc['format']='Printed' if all(pages[i]['kind'] in ('cover','print') for i in doc['photo_ids']) else 'Handwritten'
        doc['people']=[]
        for key,role,segment in connections.get(doc['id'],[]):
            if key not in people or role not in ('credited','named','printed'):
                raise ValueError('Unknown person or credit type')
            if not any(s['id']==segment for i in doc['photo_ids'] for s in pages[i]['segments']):
                raise ValueError('Credit must refer to a line on a related photo')
            doc['people'].append(dict(person=key,role=role,segment=segment))
        for i in doc['photo_ids']:
            writer=directory['writers'].get(i)
            if writer:
                if writer not in people or pages[i]['kind'] in ('print','cover'):raise ValueError('Invalid writer')
                doc['people'].append(dict(person=writer,role='writer',photo=i))
    book['people']=people
    book['writers']=directory['writers']

def write(path,data):
    path=Path(path)
    data=data.encode('utf-8') if isinstance(data,str) else data
    if path.is_file() and path.read_bytes()==data:return
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    os.replace(f.name,path)

def template(name,**values):
    source=Path('review',name).read_text()
    return re.sub(r'{{(\w+)}}',lambda m:values[m[1]],source)

def nav(active,prefix=''):
    links=[('Fairmont','Recipes'),('Authors','Authors &amp; sources'),('Story','Family story')]
    items=''.join(f'<a href="{prefix}{key}.html"'+(' aria-current="page"' if key==active else '')+f'>{label}</a>' for key,label in links)
    toggle='<button class="text-toggle" id="text-size" type="button" aria-pressed="false" title="Switch to larger print"><span aria-hidden="true">Aa</span> Larger text</button>'
    return f'''<header><div class="mast"><a class="brand" href="{prefix}Fairmont.html"><svg aria-hidden="true" viewBox="0 0 46 46" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M9 8h28M13 4h20M6 12h34a3 3 0 0 1 3 3v23a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V15a3 3 0 0 1 3-3Z M9 22h13M9 28h20M9 34h11"/><path fill="currentColor" d="M33 25l-4-4c-3-4 2-6 4-3 2-3 7-1 4 3Z"/></svg>{h(SITE_NAME)}</a><nav aria-label="Main">{items}</nav>{toggle}</div></header>'''

def page(title,active,body,prefix='',script='',description='Family recipes from Fairmont, West Virginia.'):
    return template('kitchen.html',title=h(title),site_name=h(SITE_NAME),description=h(description),prefix=prefix,nav=nav(active,prefix),body=body,script=script,stylesheet=versioned_asset('kitchen.css'),feedback_script=versioned_asset('feedback.js'))

def versioned_asset(name):
    source=Path('review',name)
    version=sha256(source.read_bytes()).hexdigest()[:12]
    return f'{source.stem}-{version}{source.suffix}'

def search_row(doc,book):
    associations=list(dict.fromkeys(link['person'] for link in doc['people']))
    names=[book['people'][k]['name'] for k in associations]
    identity=next((l for l in doc['people'] if l['role'] in ('credited','printed')),None)
    caption=book['people'][identity['person']]['name'] if identity else doc['format']
    words=[doc['title'],doc.get('source_title',''),*names,doc.get('credit',''),doc['category'],doc['format'],doc['story'],doc.get('yield','')]
    words += [r['text'] for r in doc['original']]
    words += [r['item'] for r in doc['ingredients']]
    words += [r.get('name','')+' '+r['text'] for r in doc['steps']+doc['variations']]
    for version in doc.get('versions',[]):
        words.extend([version['title'],*[r['item'] for r in version['ingredients']],*[r['text'] for r in version['steps']]])
    words += [n['text'] for n in doc['notes'].values()]
    for i in doc.get('related',[]):words.extend(s['text'] for s in book['companions'][i]['segments'])
    words += ['IMG_'+i for i in doc['photo_ids']+doc.get('related',[])]
    cooking_blob=' '.join([*[r['item'] for r in doc['ingredients']],*[r['text'] for r in doc['steps']]])
    needs_help=(doc.get('cooking_review')=='needs clarification' or 'incomplete' in doc['notes']
                or any(mark in cooking_blob for mark in ('[unclear]','[illegible]','[ingredient unclear]')))
    return dict(id=doc['id'],title=doc['title'],category=doc['category'],caption=caption,
                format=doc['format'],people=associations,needs_help=needs_help,text=' '.join(words))

def bibliography(book,obj):
    return ' · '.join(f'<a href="{h(url)}" target="_blank" rel="noreferrer">{h(title)}</a>'
                      for key in obj.get('sources',[]) for title,url in [book['bibliography'][key]])

def directory_html(book,rows):
    groups=defaultdict(list)
    for key,p in book['people'].items():
        n=sum(key in row['people'] for row in rows)
        where='Printed sources' if p['role']=='Printed source' else 'Family & contributors'
        label=f'{n} recipe'+('' if n==1 else 's')
        url='Fairmont.html#'+urlencode({'person':key})
        link=f'<a class="browse" href="{url}">{label} →</a>' if n else ''
        groups[where].append(f'<section class="profile" id="{key}"><small>{h(p["role"])}</small><h2>{h(p["name"])}</h2><p>{h(p["description"])}</p>{link}</section>')
    body='<div class="lead"><h1>Authors &amp; sources</h1><p>The relatives who shared recipes, names written on the cards, and publishers behind the clippings.</p></div>'
    for title,pieces in groups.items():
        body+=f'<h3 class="section">{title}</h3><div class="profiles">'+''.join(pieces)+'</div>'
    body+='<a class="browse" href="Fairmont.html#format=Handwritten">Browse all handwritten recipes →</a>'
    return body

def index_html(book):
    rows=[search_row(doc,book) for doc in book['recipes']]
    categories=sorted(set(d['category'] for d in rows))
    def options(items):
        return ''.join(f'<option value="{h(k)}">{h(label)}</option>' for k,label in items)
    people=sorted(((k,p['name']) for k,p in book['people'].items() if any(k in r['people'] for r in rows)),key=lambda p:p[1])
    body=template('collection.html',categories=options([(c,c) for c in categories]),people=options(people),
                  extras=''.join(f'<a href="recipes/{d["id"]}.html">{h(d["title"])} ↗</a>' for d in book['ephemera']))
    payload=json.dumps({'rows':rows,'other':[d['id'] for d in book['ephemera']],'aliases':book.get('aliases',{})} ,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    script=(f'<script type="application/json" id="data">{payload}</script>'
            f'<script src="assets/{versioned_asset("featured.js")}"></script>'
            f'<script src="assets/{versioned_asset("catalog.js")}"></script>')
    return page('Recipes','Fairmont',body,script=script),page('Authors & sources','Authors',directory_html(book,rows))

def thumbnail(doc,jpeg):
    with Image.open(io.BytesIO(jpeg)) as im:
        w,ht=im.size
        height=min(ht,round(w*.46))
        y=max(0,min(ht-height,round((doc['original'][0]['box'][1]-.025)*ht)))
        thumb=im.crop((0,y,w,y+height))
        thumb.thumbnail((760,350))
        out=io.BytesIO()
        thumb.save(out,'JPEG',quality=84,optimize=True)
        return out.getvalue()
