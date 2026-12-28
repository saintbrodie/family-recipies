"""Compile a private reading copy. No model calls or writes to human approvals."""
from collections import Counter
from pathlib import Path
from html import escape as h
import argparse, io, json, re
from urllib.parse import quote_plus, urlsplit
import catalog
from production_catalog import collect
from PIL import Image, ImageDraw, ImageFont, ImageOps
from references import read, save, sha, digest, ids, cfg, latest, reading_copy, scoped, validate
from recipe_review import apply_cooking_review, apply_copyedit
from source_highlights import apply_highlights, box_for_line

def reviewed_pages(book, pilot=True):
    if not re.fullmatch('[a-f0-9]{16}',book['reference']):raise ValueError('Invalid snapshot ID')
    snapshot=read(f"benchmarks/frozen/{book['reference']}.json")
    if digest(snapshot)[:16]!=book['reference']:
        raise ValueError('Changed reference snapshot')
    pages={}
    for raw in snapshot:
        page=reading_copy(scoped(raw))
        key=page['id']
        if not re.fullmatch('[0-9]{4}',key):raise ValueError('Invalid photo ID')
        if not page['approved'] or page!=latest(key):
            raise ValueError(f'Review changed on {key}. Reconcile the cooking edition before rebuilding.')
        validate(page,page.copy())
        pages[key]=page
    if len(pages)!=len(snapshot) or (pilot and set(pages)!=set(ids)):raise ValueError('Reference photo set changed')
    return pages

def companion_pages():
    pages={}
    inventory={r['file']:r['sha256'] for r in read('archive/inventory.json')}
    for key,row in read('data/companions.json').items():
        path=f'photos/IMG_{key}.JPG'
        if sha(path)!=inventory[path]:raise ValueError('Changed companion photo')
        segments=[dict(id=f'{key}-{n:02d}',text=t,box=[.08,y,.86,round(end-y,5)],
                       checked=False,kind='note' if key=='0609' else 'title' if n==1 else 'ingredient')
                  for n,(y,end,t) in enumerate(row['lines'],1)]
        pages[key]=dict(id=key,title=row['description'],approved=False,reader='Codex visual reading, provisional',
                        source=dict(file=path,source_sha256=inventory[path],rotation_ccw=row['rotation_ccw'],
                                    coordinates='normalized after EXIF orientation and rotation'),segments=segments)
    return pages

def compile_book(include_production=True):
    book=read('data/kitchen.json')
    pages=reviewed_pages(book)
    companions=companion_pages()
    sources=read('data/kitchen-sources.json')
    groups={ranges[0]:ranges for name,*ranges in read('config/groups.json')}
    book['batches']={'pilot':book['reference']}
    for file in sorted(Path('data/batches').glob('*.json')):
        batch=read(file)
        extra=reviewed_pages(batch,pilot=False)
        if file.stem in book['batches'] or pages.keys() & extra.keys():
            raise ValueError('Batch or photo already included: '+file.name)
        book['batches'][file.stem]=batch['reference']
        pages.update(extra)
        for name,*ranges in batch['groups']:
            if ranges[0] in groups:raise ValueError('Duplicate group')
            groups[ranges[0]]=ranges
        for field in ('recipes','ephemera'):book[field].extend(batch.get(field,[]))
    by_id={s['id']:s for p in pages.values() for s in p['segments']}
    used=[]
    documents=book['recipes']+book['ephemera']
    if len({d['id'] for d in documents})!=len(documents):raise ValueError('Duplicate document')
    for doc in documents:
        readings=[]
        for group in doc.pop('groups'):
            for interval in groups[group]:
                photo,bounds=interval.split(':')
                start,end=map(int,bounds.split('-'))
                for n in range(start,end+1):
                    key=f'{photo}-{n:02d}'
                    if key in by_id:
                        used.append(key)
                        readings.append(by_id[key])
        if not readings:raise ValueError('Empty document '+doc['id'])
        doc['original']=readings
        doc['photo_ids']=list(dict.fromkeys(r['id'].split('-')[0] for r in readings))
        available={r['id'] for r in readings}
        for photo in doc.get('related',[]):
            available.update(r['id'] for r in companions[photo]['segments'])
        doc['notes']={k:dict(kind=kind,text=t,sources=refs) for k,(kind,t,*refs) in doc.get('notes',{}).items()}
        for field,names in [('ingredients',['quantity','unit','item']),('steps',['text']),('variations',['name','text'])]:
            rows=[]
            for keys,*fields in doc.get(field,[]):
                refs=keys.split()
                if not refs or set(refs)-available:raise ValueError(f"Foreign source in {doc['id']}: {keys}")
                note=fields.pop() if len(fields)==len(names)+1 else None
                row=dict(zip(names,fields,strict=True),segments=refs)
                if note:
                    if note not in doc['notes']:raise ValueError(note)
                    row['note']=note
                if any(k[:4] in companions for k in refs):row['provisional']=True
                rows.append(row)
            doc[field]=rows
        doc.setdefault('status','editorial draft' if doc in book['recipes'] else 'cover')
        doc['sources']=list(dict.fromkeys(doc.get('sources',[])+[k for note in doc['notes'].values() for k in note['sources']]))
        for ref in doc['sources']:sources[ref]
    if Counter(used)!=Counter(by_id.keys()):raise ValueError('Reconcile group ranges with reviewed lines')
    if include_production and Path("data/production/recipe-groups.json").is_file():
        collect(book,pages,companions)
    sources.update(book.pop("catalog_sources",{}))
    if include_production:
        apply_cooking_review(book, companions, sources)
        apply_copyedit(book, companions, sources)
        apply_highlights(book)
    catalog.attribute(book,pages)
    book['bibliography']=sources
    book['companions']=companions
    book['photos']={k:{f:p[f] for f in ('revision','source','reader','approved')} for k,p in pages.items()}
    book['editorial']={'editor':'Codex','kitchen_tested':False,'family_context':'Provided by family',
                       'policy':'Reviewed text is separate from estimates, modern equivalents and commentary. Unreviewed companion readings remain provisional.'}
    return book

def preview(key,book,companion=False):
    related=book['companions'][key] if companion else None
    path=related['source']['file'] if related else f'archive/previews/{key}.jpg'
    with Image.open(path) as im:
        if related:im=ImageOps.exif_transpose(im).rotate(related['source']['rotation_ccw'],expand=True)
        edge=cfg.get('review_scope',{}).get(key,{}).get('right_edge',1)
        if edge!=1:im=im.crop((0,0,round(im.width*edge),im.height))
        im.thumbnail((1350,1550))
        buf=io.BytesIO()
        im.save(buf,'JPEG',quality=85,optimize=True)
        return edge,buf.getvalue()

def recipe_html(book,doc,edges):
    slug=doc['id']
    withheld=book.get('withheld_photos',set())
    sources=book['bibliography']
    def reading_sources(keys):
        return [key for key in keys if urlsplit(sources[key][1]).hostname not in ('foodsafety.gov','www.foodsafety.gov')]

    legacy_id=f' data-legacy-id="{h(doc["legacy_id"])}"' if doc.get('legacy_id') else ''
    aliases={old:target for old,target in book.get('aliases',{}).items() if target==slug}
    alias_data=f' data-recipe-aliases="{h(json.dumps(aliases,separators=(",",":")))}"' if aliases else ''
    trace_svg='<svg aria-hidden="true" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 11.5 11.5 4.5M6 4.5h5.5V10"/></svg>'
    def row(r,tag='ul'):
        body=' '.join(h(r[k]) for k in ('quantity','unit','item','text') if r.get(k))
        if 'name' in r:body=f'<b>{h(r["name"])}</b> · '+body
        if 'note' in r:
            note=r['note']
            body+=f' <a class="tag" href="#{slug}-{note}">{h(doc["notes"][note]["kind"])}</a>'
        btn=f'<button class="trace" type="button" data-refs="{" ".join(r["segments"])}" title="Show this line on the original card" aria-label="Show source for {h(r.get("item",r.get("text","")))}">{trace_svg}</button>'
        if tag=='ul':
            return f'<li><span class="item-body">{body}</span> {btn}</li>'
        return f'<li>{body} {btn}</li>'
    def render_rows(rows,tag):
        output=[]
        active=None
        for item in rows:
            section=item.get('section','')
            if active!=section:
                if active is not None:output.append(f'</{tag}>')
                if section:output.append(f'<h4>{h(section)}</h4>')
                output.append(f'<{tag}>')
                active=section
            output.append(row(item,tag))
        if active is not None:output.append(f'</{tag}>')
        return ''.join(output)
    def originals(lines):
        def clean_html_ctrl(text):
            text=re.sub(r'\$(\d+)\s*(?:\\f|\x0c)rac\{(\d+)\}\{(\d+)\}\$',r'\1 \2/\3',text)
            text=re.sub(r'\$(?:\\f|\x0c)rac\{(\d+)\}\{(\d+)\}\$',r'\1/\2',text)
            text=re.sub(r'\$(\d{3})\^(?:\\t|\x09)?ext\{o\}\$',r'\1°',text)
            text=re.sub(r'\$(?:\\+r|\x0d)?ightarrow\$|\$\\+rightarrow\$','→',text)
            text=re.sub(r'(?<=\d)[\x00\x02\x05](?![0-9])','°',text)
            text=re.sub(r'(?<=[A-Za-z])[\x00\x1d](?=\s|$)','®',text)
            text=re.sub(r'(?<=[A-Za-z])\x1d(?=[A-Za-z])',' — ',text)
            text=re.sub(r'[\x00-\x08\x0b-\x1f]+',' [?] ',text)
            return text
        rows=[]
        for line in lines:
            boxes=line.get('highlight', [line['box']] if box_for_line(line['box']) else [])
            encoded=h(json.dumps(boxes,separators=(',',':')),quote=True)
            rows.append(f'<p id="line-{line["id"]}" tabindex="0" data-boxes="{encoded}">'
                        f'<small>{line["id"]}</small> {h(clean_html_ctrl(line["text"]))}</p>')
        return ''.join(rows)
    is_recipe=doc in book['recipes']
    page_class=' class="recipe-page"' if is_recipe else ''
    parts=[f'<div class="crumb" id="top"><a class="back" href="../Fairmont.html">← All recipes</a><a href="../Fairmont.html#category={quote_plus(doc["category"])}">{h(doc["category"])}</a></div>' if doc["status"]!="cover" else '<div class="crumb" id="top"><a href="../Fairmont.html">← All recipes</a></div>',
           f'<article id="{slug}"{page_class}{legacy_id}{alias_data}><div class="recipe-header"><div class="recipe-heading"><h1>{h(doc["title"])}</h1>']
    meta_bits=[h(doc['format'])]
    for link in doc['people']:
        key=link['person']
        label=catalog.ROLES[link['role']]
        name=book['people'][key]['name']
        chip=f'{label} <a href="../Fairmont.html#person={key}">{h(name)}</a>'
        if chip not in meta_bits:meta_bits.append(chip)
    for k in ('credit','yield'):
        if k in doc and (k!='credit' or len(meta_bits)==1 or doc.get('status')=='provisional' or doc['format']=='Printed'):
            meta_bits.append(h(doc[k]))
    parts.append('<div class="people">'+' · '.join(meta_bits)+'</div>')
    provenance=[]
    if doc['format']=='Handwritten' and not any(link['role']=='writer' for link in doc['people']):
        provenance.append('Card writer unconfirmed.')
    if doc.get('pairing'):
        provenance.append(doc['pairing'])
    if doc.get('duplicate_photos'):
        references=', '.join('IMG_'+i for i in doc['duplicate_photos'])
        provenance.append('Additional copies included below: '+references+'.')
    if doc['status']=='provisional':
        provenance.append('The pairing and the quantities in Part I are provisional.')
    if doc['status']=='historical' and not doc.get('adaptation'):
        provenance.append('Historical recipe preserved in its original wording.')
    if is_recipe:
        star_svg='<svg aria-hidden="true" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="m10 2.5 2.3 4.7 5.2.7-3.8 3.6.9 5.2L10 14.2 5.4 16.7l.9-5.2L2.5 7.9l5.2-.7Z"/></svg>'
        note_svg='<svg aria-hidden="true" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M13.8 3.2a2.1 2.1 0 0 1 3 3L7.5 15.5l-4 1 1-4Z"/></svg>'
        print_svg='<svg aria-hidden="true" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 7V3.5h10V7M5 14H3.5A1.5 1.5 0 0 1 2 12.5v-3A1.5 1.5 0 0 1 3.5 8h13A1.5 1.5 0 0 1 18 9.5v3a1.5 1.5 0 0 1-1.5 1.5H15M5 11.5h10v5H5Z"/></svg>'
        share_svg='<svg aria-hidden="true" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13V3.5m0 0L6.5 7M10 3.5 13.5 7M4 12.5v3a1.5 1.5 0 0 0 1.5 1.5h9a1.5 1.5 0 0 0 1.5-1.5v-3"/></svg>'
        parts.append(f'<div class="feedback-actions recipe-actions"><button class="action" id="favorite" type="button" aria-pressed="false" disabled>{star_svg}<span>Favorite</span></button><a class="action" href="#family-feedback" id="open-feedback">{note_svg}<span>Leave a note</span></a><a class="action" href="#author-fields" id="open-author">Assign an author</a><button class="action ghost" id="print-recipe" type="button">{print_svg}<span>Print</span></button><button class="action ghost" id="share-recipe" type="button">{share_svg}<span>Share</span></button><span class="by" id="favorite-status" role="status"></span></div>')
    if is_recipe and doc['photo_ids']:
        all_photos=doc['photo_ids']+doc.get('related',[])
        available=[(idx,key) for idx,key in enumerate(all_photos) if key not in withheld]
        parts.append('<div class="card-links">')
        if len(all_photos)==2 and len(available)==2:
            parts.append('<button class="card-peek link-quiet" type="button" data-index="1">Card back ↗</button>')
        source_label='Original cards &amp; wording' if len(all_photos)>1 else 'Original wording'
        parts.append(f'<a class="link-quiet open-sources" href="#original-sources">{source_label}</a></div>')
        parts.append('</div>')
        if available:
            idx,key=available[0]
            asset='companion-'+key if key in doc.get('related',[]) else key
            if len(all_photos)==1:
                label='Original card'
            elif len(all_photos)==2:
                label='Card front' if idx==0 else 'Card back'
            else:
                label=f'Card {idx+1} of {len(all_photos)}'
            parts.append(f'<div class="card-strip"><button class="card-peek card-preview" type="button" data-index="{idx}">'
                         f'<img src="../assets/{asset}.jpg" alt="" decoding="async">'
                         f'<span><strong>{label}</strong><span>Enlarge ↗</span></span></button></div>')
    else:
        parts.append('</div>')
    parts.append('</div>')
    if doc['story']:parts.append('<p class="story">'+h(doc['story'])+'</p>')
    parts.append('<div class="grid">')
    for title,field,tag in [('Ingredients','ingredients','ul'),('Directions','steps','ol'),('Family variations' if doc.get('cooking_review') else 'Variations','variations','ul')]:
        if doc[field]:
            adaptation=doc.get('adaptation') if field=='steps' else None
            version=f'<p class="by direction-version">{h(adaptation)}</p>' if adaptation and adaptation!='Cooking adaptation' else ''
            parts.append(f'<section><h3>{title}</h3>{version}'+render_rows(doc[field],tag)+'</section>')
    parts.append('</div>')
    for version in doc.get('versions',[]):
        label=h(version['title'])
        refs=', '.join('IMG_'+i for i in version['photo_ids'])
        parts.append(f'<details><summary>Another version · {label}</summary><p class="by">{refs}</p><div class="grid">')
        version_fields=[('Ingredients','ingredients','ul')]
        if doc['status']!='historical':
            version_fields.append(('Directions','steps','ol'))
        for title,field,tag in version_fields:
            if version[field]:parts.append(f'<section><h3>{title}</h3>'+render_rows(version[field],tag)+ '</section>')
        parts.append('</div>')
        if version.get('note'):
            parts.append(f'<p class="by">{h(version["note"])}</p>')
        parts.append('</details>')
    note_sources=doc['sources']+[key for note in doc['notes'].values() for key in note['sources']]
    by_url={sources[key][1]:key for key in reading_sources(note_sources)}
    if doc['notes'] or by_url:
        parts.append('<section class="recipe-notes" aria-labelledby="recipe-notes-heading"><h3 id="recipe-notes-heading">Recipe notes</h3>')
        for code,note in doc['notes'].items():
            parts.append(f'<p id="{slug}-{code}"><b>{h(note["kind"])}</b> · {h(note["text"])}</p>')
        if by_url:
            links=catalog.bibliography(book,{'sources':list(by_url.values())})
            parts.append(f'<p class="note-sources"><b>References</b> · {links}</p>')
        parts.append('</section>')
    parts.append('<details id="original-sources"><summary>Original wording &amp; photographs</summary>')
    if doc.get('source_title'):
        parts.append(f'<p class="by provenance">Earlier archive title · {h(doc["source_title"])}</p>')
    if provenance:
        parts.append('<p class="by provenance">'+h(' '.join(provenance))+'</p>')
    for key in doc['photo_ids']+doc.get('related',[]):
        other=book['companions'][key] if key in doc.get('related',[]) else None
        asset='companion-'+key if other else key
        label=('Unreviewed · '+other['title']) if other else ('Reviewed transcription' if book['photos'][key]['approved'] else 'Archive transcription draft')
        lines=other['segments'] if other else [r for r in doc['original'] if r['id'][:4]==key]
        full_photo=f'<a class="local-photo" href="../../../photos/IMG_{key}.JPG" target="_blank" rel="noreferrer">Full original photo ↗</a>' if doc.get('production') and not book.get('hosted') else ''
        if key in withheld:
            label='Recipe transcription · photo kept in the private archive'
            figure=f'<figure data-withheld="true" data-photo="{key}" data-edge="{edges[asset]}"><img src="../assets/{asset}.jpg" alt="Source photo kept private"></figure>'
        else:
            figure=f'<figure data-photo="{key}" data-edge="{edges[asset]}"><img src="../assets/{asset}.jpg" alt="Source photograph {key}"></figure>'
        parts.append(f'<h3 id="source-{key}">IMG_{key} · {h(label)}</h3>{full_photo}<div class="source">{figure}<div class="transcript">{originals(lines)}</div></div>')
    parts.append('</details>')
    if doc in book['recipes']:
        names=sorted({person['name'] for person in book['people'].values()
                      if person['role']!='Printed source'},key=str.casefold)
        options=''.join(f'<option value="{h(name)}"></option>' for name in names)
        parts.append(catalog.template('feedback-form.html',author_options=options))
    parts.append('<a class="back-top" href="#top">↑ Back to top</a></article>')
    parts.append(f'<footer>{h(catalog.SITE_NAME)} · US measures · Tap ↗ to view a line on the original card.</footer>')
    summary=doc['story'] or f"{doc['category']} · {doc['format']} family recipe from {catalog.SITE_NAME}."
    script=f'<script src="../assets/{catalog.versioned_asset("recipe.js")}"></script>'
    return catalog.page(doc['title'],'Fairmont',''.join(parts),'../',script,description=summary)

def prepare_hosted(book):
    policy=read('config/hosted-preview-policy.json')
    book['hosted']=True
    book['withheld_photos']=set(policy['withhold_photos'])
    withheld_lines=set(policy['withhold_lines'])
    for doc in book['recipes']+book['ephemera']:
        referenced={segment for version in [doc,*doc.get('versions',[])]
                    for field in ('ingredients','steps','variations')
                    for row in version.get(field,[]) for segment in row['segments']}
        if referenced & withheld_lines:
            raise ValueError(f'Recipe links to an address line in {doc["id"]}')
        doc['original']=[row for row in doc['original'] if row['id'] not in withheld_lines]

def private_photo_placeholder():
    image=Image.new('RGB',(760,350),'#eee8dc')
    draw=ImageDraw.Draw(image)
    font=ImageFont.load_default(size=28)
    draw.text((380,175),'Photo kept in the private archive',anchor='mm',font=font,fill='#42453e')
    output=io.BytesIO()
    image.save(output,'JPEG',quality=85)
    return output.getvalue()

def publish_local(book,folder):
    assets=folder/'assets'
    recipes_dir=folder/'recipes'
    docs=book['recipes']+book['ephemera']
    edges={}
    thumbs={}
    kept_assets={'kitchen.css','catalog.js','recipe.js','feedback.js'}
    catalog.write(assets/'recipe-box-hero.webp',Path('review/recipe-box-hero.webp').read_bytes())
    for doc in book['recipes']:thumbs.setdefault(doc['photo_ids'][0],[]).append(doc)
    for key in book['photos']:
        withheld=key in book.get('withheld_photos',set())
        edges[key],jpeg=(1,private_photo_placeholder()) if withheld else preview(key,book)
        catalog.write(assets/f'{key}.jpg',jpeg)
        kept_assets.add(f'{key}.jpg')
        for doc in thumbs.get(key,[]):
            name='thumb-'+doc['id']+'.jpg'
            catalog.write(assets/name,jpeg if withheld else catalog.thumbnail(doc,jpeg))
            kept_assets.add(name)
    referenced_companions={key for doc in docs for key in doc.get('related',[])}
    for key in referenced_companions:
        asset='companion-'+key
        edges[asset],jpeg=preview(key,book,companion=True)
        catalog.write(assets/f'{asset}.jpg',jpeg)
        kept_assets.add(f'{asset}.jpg')
    for name in ['kitchen.css','catalog.js','recipe.js','feedback.js']:
        catalog.write(assets/name,Path('review',name).read_bytes())
    for name in ['kitchen.css','recipe.js','catalog.js','feedback.js','featured.js','cards.js']:
        versioned=catalog.versioned_asset(name)
        catalog.write(assets/versioned,Path('review',name).read_bytes())
        stem,suffix=name.split('.')
        for stale in assets.glob(f'{stem}-*.{suffix}'):
            if stale.name!=versioned:stale.unlink()
    kept_recipes=set()
    for doc in docs:
        name=doc['id']+'.html'
        catalog.write(recipes_dir/name,recipe_html(book,doc,edges))
        kept_recipes.add(name)
    for stale in recipes_dir.glob('*.html'):
        if stale.name not in kept_recipes:stale.unlink()
    for stale in assets.glob('*.jpg'):
        if stale.name not in kept_assets:stale.unlink()
    home,collection,directory=catalog.collection_pages(book)
    catalog.write(assets/'recipe-ids.json',json.dumps([doc['id'] for doc in book['recipes']]))
    story=catalog.template('story.html',subtitle=h(book['subtitle']),intro=h(book['introduction']),context=h(book['context']),
                           writer=h(book['people']['dorothy-preston']['description']),links=catalog.bibliography(book,book))
    catalog.write(folder/'Story.html',catalog.page('Family story','Story',story))
    catalog.write(folder/'Authors.html',directory)
    if book.get('aliases'):
        lines=[]
        for old,new in sorted(book['aliases'].items()):
            lines.append(f'/recipes/{old} /recipes/{new} 301')
            lines.append(f'/recipes/{old}.html /recipes/{new} 301')
        catalog.write(folder/'_redirects','\n'.join(lines)+'\n')
    if not book.get('hosted'):
        save(folder/'recipes.json',book)
    catalog.write(folder/'index.html',home)
    catalog.write(folder/'Fairmont.html',collection)

def build():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hosted',type=Path,help='Build a hosted copy with the preview privacy policy')
    args=parser.parse_args()
    book=compile_book()
    if args.hosted:
        if args.hosted.resolve()==Path('exports/private').resolve():
            parser.error('Choose a separate directory for the hosted copy')
        prepare_hosted(book)
    publish_local(book,args.hosted or Path('exports/private'))
    print(len(book['recipes']),'recipe entries,',len(book['ephemera']),'archive records,',len(book['photos']),'source photos')
if __name__=='__main__':build()
