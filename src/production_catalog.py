"""Build provisional cooking drafts from production transcriptions and explicit source groups."""
import re, unicodedata
from collections import Counter
from pathlib import Path
from references import read, latest, review_ids, ids, clean_text

def slugify(title):
    text = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode('ascii')
    text = re.sub(r"[’'`]+", '', text.lower())
    slug = re.sub(r'[^a-z0-9]+', '-', text).strip('-')
    if len(slug) > 64:
        slug = slug[:64].rsplit('-', 1)[0] or slug[:64]
    return slug or 'recipe'

NUMBER = r'(?:\d+\s+)?\d+/\d+|(?:\d+\s*)?[¼½¾⅛⅜⅝⅞⅓⅔]|\d+(?:\.\d+)?'
AMOUNT = re.compile(rf'^({NUMBER}(?:\s*(?:to|[–-])\s*(?:{NUMBER}))?)\s*(.*)',re.I)
UNIT = re.compile(r'^(?:#|(?:cups?|c|tables\s+spoon|tablespoons?|tablesp|tables|tbsps?|tblep|tbls?|T|'
                  r'teaspoons?|teasps?|tesps?|teasy|tsps?|teas|ounces?|oz|pounds?|lbs?|quarts?|qts?|'
                  r'pints?|pts?|cans?|packages?|pkgs?|sticks?|cloves?|boxes?|bags?)(?![\w])\.?)\s*',re.I)
VERB = re.compile(r'^\s*(?:\(?\d+[.)]\s*)?(?:preheat|heat\s+(?:the\s+)?(?:oven|together|vinegar|water|oil|milk|butter|sugar|over|until|&)|mix\b|add\b|stir\b|beat\b|bake\b|roll\b|put\b|melt\b|combine\b|grease\b|generously\s+grease\b|blend\b|sift\b|cook\b|cream\s+(?:together|the|butter|margarine|oleo|cheese|sugar|shortening)|place\b|pour\b|bring\b|drain\b|dissolve\b|fold\b|sprinkle\b|chill\b|cut\b|refrigerate\b|boil\b|serve\b|on package\b|let\b|cover\b|peel\b|over med(?:ium)? heat|make a (?:batter|paste)\b|preheated oven|remove\b|spread\b|continue\s+baking\b|empty\b|press\b|tamp\b|saut[eé]\b|whip\b|brown\b|spoon\b|cool\b|drop\b|work\s+all\b|in\s+(?:a\s+)?(?:large|medium|small)\s+(?:bowl|saucepan|skillet|pan|pot)\b|herb\s+bag\s*:)',re.I)
SECTION = re.compile(r'^(graham cracker crust|filling|topping|dough|icing|sauce|crust|frosting|glaze|ingredients)\s*[:.]*$',re.I)
INLINE_SECTION = re.compile(r'^(graham cracker crust|filling|topping|dough|icing|sauce|crust|frosting|glaze|ingredients)\s*:\s*(.+)$',re.I)
INLINE_METHOD = re.compile(r'[.!?]\s+(?=(?:cut|put|press|cream|saut[eé]|whip|brown|bake|mix|add|stir|beat|combine|cook|heat|place|pour|fold|chill|refrigerate|cool|drop|in\s+(?:a\s+)?(?:large|medium|small)\s+(?:bowl|saucepan|skillet|pan|pot))\b)',re.I)
UNITS = {'c':'cup','#':'lb','tbl':'tbsp','tbls':'tbsp','tblep':'tbsp','tables':'tbsp','tables spoon':'tbsp','tablesp':'tbsp','tbs':'tbsp','tbsps':'tbsp','tablespoon':'tbsp','tablespoons':'tbsp','tsps':'tsp','teaspoon':'tsp','teaspoons':'tsp','teas':'tsp','teasp':'tsp','teasps':'tsp','tesp':'tsp','tesps':'tsp','teasy':'tsp','ounce':'oz','ounces':'oz','pound':'lb','pounds':'lb','lbs':'lb','pkg':'package','pkgs':'packages'}
FRACTIONS = {'1/2':'½','1/3':'⅓','2/3':'⅔','1/4':'¼','3/4':'¾','1/8':'⅛','3/8':'⅜','5/8':'⅝','7/8':'⅞'}
YIELD_LINE = re.compile(rf'^(?:{NUMBER})(?:\s*(?:to|[–-])\s*(?:{NUMBER}))?\s+servings?\.?$',re.I)

def cooking_text(text):
    text = clean_text(text)
    # Decode LaTeX math and control-character escapes emitted by vision OCR
    # without ever inventing a missing numeric glyph.
    text = re.sub(r'\$(\d+)\s*(?:\\f|\x0c)rac\{(\d+)\}\{(\d+)\}\$',r'\1 \2/\3',text)
    text = re.sub(r'\$(?:\\f|\x0c)rac\{(\d+)\}\{(\d+)\}\$',r'\1/\2',text)
    text = re.sub(r'\$(\d{3})\^(?:\\t|\x09)?ext\{o\}\$',r'\1°F',text)
    text = re.sub(r'\$(?:\\+r|\x0d)?ightarrow\$|\$\\+rightarrow\$','',text)
    text = re.sub(r'(\b[234]\d[05])[\x00\x02\x05]\s*F\b',r'\1°F',text)
    text = re.sub(r'(\b[234]\d[05])[\x00\x02\x05](?![0-9])',r'\1°F',text)
    text = re.sub(r'(?<=[A-Za-z])[\x00\x1d](?=\s|$)','®',text)
    text = re.sub(r'(?<=[A-Za-z])\x1d(?=[A-Za-z])',' — ',text)
    text = re.sub(r'(?<=\()\x1d\s*|\b(\d+)\x1d(?=\s*\d/\d)',lambda m:m.group(1)+' ' if m.group(1) else '',text)
    # Encode any remaining unreadable glyph as a gap. Never infer a missing numeric glyph.
    text = re.sub(r'[\x00-\x08\x0b-\x1f]+',' [unclear] ',text)
    text = re.sub(r'\[\?\]','[illegible]',text)
    text = re.sub(r'(?<!\d)([137]/[248]|[12]/3)(?!\d)',lambda m:FRACTIONS.get(m[0],m[0]),text)
    text = re.sub(r'\b(catsup|olio|oleo|margine|margerine|cresco)\b',
                  lambda m:{'catsup':'ketchup','olio':'margarine','oleo':'margarine','margine':'margarine','margerine':'margarine','cresco':'vegetable shortening'}[m[0].lower()],text,flags=re.I)
    text = re.sub(r'(\b[234]\d\d)\s*°(?![FC])',r'\1°F',text,flags=re.I)
    text = re.sub(r'\b(bake\s+)([234]):(\d[05])\b',r'\1\2\3°F',text,flags=re.I)
    return ' '.join(text.split())

def ingredient(text,ids,section,finalize=True):
    match = AMOUNT.match(text)
    quantity, item = match.groups() if match else ('',text)
    unit = ''
    if quantity and (um:=UNIT.match(item)):
        unit = um[0].strip().rstrip('.')
        unit = 'tbsp' if unit=='T' else UNITS.get(unit.lower(),unit.lower())
        item = item[um.end():]
    if finalize and not item:
        item = '[ingredient unclear]'
    return dict(quantity=quantity,unit=unit,item=item,segments=ids,section=section)

# Measurements, times and names often end in periods on the source cards.
ABBREVIATION = re.compile(
    r"(?:\b(?:oz|lbs?|tbsp|tsp|teas|teasp|pkg|pkgs|approx|med|lg|sm|pt|qt|st|mr|mrs|ms|dr|phil|c|t|f)|(?:\b[A-Z]\.)+[A-Z])\.$",
    re.I,
)
TIME_ABBREVIATION = re.compile(r"\b(?:min|mins|hr|hrs|sec|secs)\.$",re.I)
ACTION = (
    r"preheat|prepare|mix|add|stir|beat|bake|roll|put|melt|combine|grease|blend|cook|"
    r"place|pour|bring|drain|dissolve|fold|chill|cut|refrigerate|boil|serve|cover|"
    r"peel|remove|spread|sprinkle|simmer|let|transfer|cool|knead|shape|fill|top|divide"
)
SENTENCE_BREAK = re.compile(r'[.!?](?:["”)]*)\s+(?=[A-Z])')
CLAUSE_BREAK = re.compile(rf";\s+(?=(?:{ACTION})\b)|\s+(?=then\s+(?:{ACTION})\b)",re.I)

def inline_method(text):
    for match in INLINE_METHOD.finditer(text):
        prefix=text[:match.start()+1]
        if not ABBREVIATION.search(prefix):
            return prefix,text[match.end():]
    return None

def split_directions(step):
    text = step['text']
    starts=[0]
    for m in SENTENCE_BREAK.finditer(text):
        before=text[:m.start()+1]
        if ABBREVIATION.search(before):
            continue
        if TIME_ABBREVIATION.search(before) and not re.match(rf'(?:{ACTION})\b',text[m.end():],re.I):
            continue
        starts.append(m.end())
    for m in CLAUSE_BREAK.finditer(text):
        if not any(abs(m.end()-start)<40 for start in starts) and len(text)-m.end()>=22:
            starts.append(m.end())
    starts=sorted(set(starts))
    output=[]
    for start,end in zip(starts,starts[1:]+[len(text)]):
        excerpt=text[start:end].strip()
        if not excerpt:
            continue
        refs=[key for left,right,key in step['_spans'] if left<end and right>start]
        output.append(dict(text=excerpt,segments=list(dict.fromkeys(refs)),section=step['section']))
    return output

def cooking_rows(lines,title,photo,card_edits):
    ingredients,steps=rows_for(lines,title)
    file='data/production/direction-edits.json'
    if (edits:=read(file).get(photo)):
        steps=[dict(text=text,segments=refs.split()) for refs,text in edits]
    card=card_edits.get(photo,{})
    if 'ingredients' in card:
        ingredients=[ingredient(text,refs.split(),section[0] if section else '')
                     for refs,text,*section in card['ingredients']]
    if 'steps' in card:
        steps=[dict(text=text,segments=refs.split(),section=section[0] if section else '')
               for refs,text,*section in card['steps']]
    return ingredients,steps

def rows_for(lines,title):
    ingredients,steps = [],[]
    section = ''
    method = False
    blocked = False
    normalized=[cooking_text(s['text']) for s in lines]
    title_stem=re.sub(r'\s*\(half recipe\)$','',title,flags=re.I).casefold()
    for n,s in enumerate(lines):
        text = normalized[n]
        if not text:continue
        if n==0 and (s['kind']=='title' or bool(re.search(r'^from the kitchen|^my favorite recipe|^untitled',text,re.I)) or
                     title_stem==re.sub(r'^½\s+recipe\s+','',text,flags=re.I).casefold() or
                     not AMOUNT.match(text) and not VERB.match(text)):
            continue
        if SECTION.fullmatch(text):
            section=text.rstrip(': .').title()
            method=False
            blocked=False
            continue
        if (sec:=INLINE_SECTION.match(text)):
            section=sec[1].title()
            text=sec[2].strip()
            method=False
            blocked=False
        if not method and not steps and (YIELD_LINE.fullmatch(text) or re.search(r'\b(?:serves|makes|yield)\b',text,re.I)):
            continue
        if text.lower() in ('over','(over)','page 1','topping over') or text in ('→','2','(2)'):
            continue
        if not method and not ingredients and (
            re.match(r'^\d+\s*g\s+fat\b',text,re.I)
            or re.fullmatch(r'\d+|(?:[234]\d[05]\s*°F)',text,re.I)
            or (n<=4 and (title.casefold()==text.casefold() or re.match(r'^1-\d+\s*inch\s+pie$',text,re.I)))
        ):
            continue
        if not method and not ingredients and n==1 and re.match(r'^zucchini\s+tiel+a\b',text,re.I):
            continue
        if VERB.match(text):
            method=True
            blocked=False
        quantity_line=AMOUNT.match(text)
        next_line=normalized[n+1] if n+1<len(normalized) else ''
        unit_line=quantity_line and UNIT.match(quantity_line[2])
        if method and unit_line and (AMOUNT.match(next_line) or
                                    re.match(r'^(?:\d+\s+(?:eggs?|sticks?)|\d+\s*#)',next_line,re.I)):
            method=False
        if not method and (quantity_line or re.match(r'^(?:dash|pinch|salt|pepper|flour|butter|milk|water|oil|chopped|seasoned|vegetable cooking)\b',text,re.I)):
            if (split:=inline_method(text)):
                ingredients.append(ingredient(split[0],[s['id']],section,finalize=False))
                method=True
                blocked=False
                steps.append(dict(text=split[1],segments=[s['id']],section=section,_spans=[(0,len(split[1]),s['id'])]))
            else:
                ingredients.append(ingredient(text,[s['id']],section,finalize=False))
                blocked=False
        elif method:
            if steps and not VERB.match(text) and not blocked and steps[-1]['section']==section:
                old = steps[-1]
                if old['text'].endswith('-') and text[0].islower():
                    start=len(old['text'])-1
                    old['text']=old['text'][:-1]+text
                else:
                    start=len(old['text'])+1
                    old['text']+=' '+text
                old['segments'].append(s['id'])
                old['_spans'].append((start,len(old['text']),s['id']))
            else:
                steps.append(dict(text=text,segments=[s['id']],section=section,_spans=[(0,len(text),s['id'])]))
        elif ingredients and not blocked and not re.search(r'\b(?:from the kitchen|serves|yield)\b',text,re.I):
            if (split:=inline_method(text)):
                item=ingredients[-1]
                item['item']=(item['item']+' '+split[0]).strip()
                item['segments'].append(s['id'])
                method=True
                blocked=False
                steps.append(dict(text=split[1],segments=[s['id']],section=section,_spans=[(0,len(split[1]),s['id'])]))
            else:
                item=ingredients[-1]
                item['item']=(item['item']+' '+text).strip()
                item['segments'].append(s['id'])
        else:
            blocked=True
    for item in ingredients:
        if not item['item']:
            item['item']='[ingredient unclear]'
    return ingredients,[part for step in steps for part in split_directions(step)]

def category(title):
    for kind, pattern in (
        ('Preserves',r'pickle|jam\b|relish|canned|four quarts? of peppers|four-quart pepper|hot stuff peppers|peppers? (?:\(|for jars)|dad[’\']s hot peppers'),
        ('Pasta',r'pasta|spaghetti|lasagn|noodles|raviol|linguin'),
        ('Desserts',r'cake|pie\b|cookies?|candy|fudge|frosting|icing|brownie|pudding|brittle|fruit cocktail|bars\b|dessert|cobbler|turtle|sweet dough|cream puffs?|nut rolls|jelly roll|pumpkin roll|pumpkin delight|christmas jello|cream cheese pinches|chocolate chip filling|orange ricotta cream|shortcake'),
        ('Bread traditions',r'bread|sourdough|dough|rolls\b|pancake|waffle|pretzel|flapjack|butter horns|bubble loaf|puff pastry|(?<!chicken and )biscuits?'),
        ('Main dishes',r'chicken|turkey|sausage|dumpling|meat|ham\b|beef|stew|hot dog|casserole|wiener|fish|cod\b|haddock|enchilada|pigg|pigs in a blanket|tiella|pepperoni and hot'),
        ('Drinks',r'punch|wine')):
        if re.search(pattern,title,re.I):return kind
    return 'Starters and sides'

def collect(book,pages,companions):
    config=read('data/production/recipe-groups.json')
    edits_file=Path('config/production-card-edits.json')
    card_edits=read(edits_file) if edits_file.is_file() else {}
    private_edits=Path('data/production/card-edits.json')
    if private_edits.is_file():
        card_edits.update(read(private_edits))
    production={i:latest(i) for i in review_ids() if i not in ids and i not in pages}
    if not production:return
    printed={'0386','0387','0388','0389','0390','0391','0392','0393','0394','0420','0433','0486','0488',
             '0497','0498','0499','0500','0504','0515','0524','0525','0526','0704'}
    printed.update(config.get('printed',[]))
    for i in production.keys() & printed:
        production[i]['kind']='print'
    # IMG_0526's OCR read the neighboring advertisement. Preserve that output
    # and add the directly visible recipe in the right half of the clipping.
    if '0526' in production:
        visible=['ZUCCHINI BARS','3 cups zucchini, sliced thin','1 cup Bisquick',
                 '½ cup chopped onions','½ cup Parmesan cheese','½ cup oil','4 eggs, beaten',
                 '2 tablespoon chopped fresh parsley','½ teaspoon season salt',
                 '½ teaspoon garlic powder','½ teaspoon oregano',
                 'Mix well with wooden spoon. Grease 9 x 13 pan.',
                 'Bake at 375 degrees for 30–35 minutes until golden brown. Cut into squares.']
        right=[.52,.28,.47,.69]
        production['0526']['segments']+= [dict(id=f'0526-v{n:02}',text=t,box=right,kind='title' if n==0 else 'note',
                                             flagged=False,checked=False,critical=n>0) for n,t in enumerate(visible)]
    grouped={}
    assigned=set()
    for group in config['pairs']:
        keys=group.split()
        if set(keys)-production.keys():continue
        if set(keys)&assigned:raise ValueError('Repeated pairing '+group)
        grouped[keys[0]]=keys
        assigned.update(keys)
    grouped.update({i:[i] for i in production if i not in assigned})
    edits=read('data/production/ai-review-decisions.json')['photos']
    coverage=Counter()
    extra_sources={}
    def source_line(i):
        return production[i]['segments']
    def title_for(i):
        if i in config['titles']:return config['titles'][i]
        title=production[i]['title']
        raw=source_line(i)[0]['text']
        if title.startswith('IMG_'):title=cooking_text(raw)
        if title.startswith(('From the kitchen','Here\'s what','My Favorite','Untitled','(<')) and len(source_line(i))>1:
            title=cooking_text(source_line(i)[1]['text'])
        if len(title)>80 or not title or re.match(r'^\d|^(?:mix|add|beat|on |then |let )',title,re.I):
            return f'Untitled recipe · IMG_{i}'
        return title

    def attach(doc,keys):
        for i in keys:
            doc['original'].extend(source_line(i))
            coverage[i]+=1
            if i not in doc['photo_ids']:doc['photo_ids'].append(i)

    def notes_for(doc,keys):
        for i in keys:
            if d:=edits.get(i):
                reading_notes=doc.setdefault('reading_notes',{})
                reading_notes[f'photo-{i}']=dict(kind=f'Source notes · IMG_{i}',text=d['note'],sources=[])
                for index,research in enumerate(d.get('research',[]),1):
                    key=f'research-{i}-{index}'
                    extra_sources[key]=[f'Comparison for IMG_{i}',research['url']]
                    reading_notes[key]=dict(kind='Cooking estimate',text=research['proposal'],sources=[key])

    def version(doc,keys,title):
        lines=[s for key in keys for s in source_line(key)]
        ingredients,steps=cooking_rows(lines,title,keys[0],card_edits)
        card=card_edits.get(keys[0],{})
        version=dict(title=title,photo_ids=keys,ingredients=ingredients,steps=steps)
        if card.get('note'):
            version['note']=card['note']
        doc.setdefault('versions',[]).append(version)

    for slug, roots in config['pilot_copies'].items():
        doc=next(d for d in book['recipes'] if d['id']==slug)
        for i in roots:
            if i not in grouped:continue
            keys=grouped.pop(i)
            if i in doc.get('related',[]):
                # Reuse the existing companion photo on the page and preserve its
                # independently read transcript. Map its trace to the full archive.
                doc['related'].remove(i)
                if i=='0609':
                    for r in doc['ingredients']+doc['steps']:
                        r['segments']=[k for ref in r['segments'] for k in (['0609-09','0609-10'] if ref=='0609-01' else [ref])]
                if i=='0600':
                    raw=production[i]['segments']
                    for s in raw:
                        if s['id']=='0600-02':s['text']='1 lb. vanilla wafers'
                        if s['id']=='0600-03':s['text']='1 can (#2) crushed pineapple (do not drain)'
            elif not card_edits.get(i,{}).get('copy_only'):
                version(doc,keys,title_for(i))
            else:
                doc.setdefault('duplicate_photos',[]).extend(keys)
            attach(doc,keys)
            notes_for(doc,keys)

    for primary, keys in list(grouped.items()):
        secondary=config['copies'].get(primary,[])+config['variants'].get(primary,[])
        if any(primary in group for group in [*config['copies'].values(),*config['variants'].values()]):continue
        title=title_for(primary)
        if primary in config['splits']:
            lines=source_line(primary)
            count=0
            for start,end,label in config['splits'][primary]:
                selected=[s for s in lines if start<=int(s['id'].rsplit('-',1)[1])<=end]
                count+=len(selected)
                make(book,primary,label,selected,keys,notes_for,False,card_edits,suffix=f'-{start}')
            if count!=len(lines):raise ValueError('Split missed lines '+primary)
            coverage[primary]+=1
            continue
        archival=primary in config['source_only']
        doc=make(book,primary,title,[s for i in keys for s in source_line(i)],keys,notes_for,archival,card_edits)
        for i in keys:coverage[i]+=1
        if len(keys)>1:
            doc['pairing']='Grouped by photo sequence and matching text. The source views show the order used in this draft.'
        for other in secondary:
            if other not in grouped:continue
            other_keys=grouped[other]
            attach(doc,other_keys)
            notes_for(doc,other_keys)
            if other in config['variants'].get(primary,[]):
                version(doc,other_keys,title_for(other)+' · IMG_'+other)
            else:
                doc.setdefault('duplicate_photos',[]).extend(other_keys)
    if coverage!=Counter(production.keys()):
        raise ValueError('Expected one archive placement per production photo: '+str(Counter(production.keys())-coverage))
    completion=read('data/production/completion-edits.json')
    applied=set()
    for doc in book['recipes']+book['ephemera']:
        key=doc['id']
        if key in completion:
            applied.add(key)
            patch=completion[key]
            if patch['ingredients']:
                doc['ingredients']=[ingredient(text,refs.split(),'') for refs,text in patch['ingredients']]
            if patch['steps']:
                doc['steps']=[dict(text=text,segments=refs.split()) for refs,text in patch['steps']]
            if not patch['open']:
                doc['notes'].pop('incomplete',None)
            else:
                doc['notes']['incomplete']['text']='The family version is incomplete. See the source note below for the missing details and a separate complete recipe.'
            refs=[]
            for index,source in enumerate(patch['sources']):
                code=f'completion-{key}-{index}'
                extra_sources[code]=source
                refs.append(code)
            doc['notes']['completion']=dict(kind=patch['kind'],text=patch['note'],sources=refs)
            doc['sources'].extend(refs)
            doc['completion_status']='open' if patch['open'] else patch['kind']
            if doc['steps'] and patch['kind'] in ('Adaptation','Serving suggestion','Companion method'):
                for step in doc['steps']:
                    step['note']='completion'
        known={s['id'] for s in doc['original']}
        for i in doc.get('related',[]):
            known.update(s['id'] for s in companions[i]['segments'])
        if len({s['id'] for s in doc['original']})!=len(doc['original']):
            raise ValueError('Repeated source line in '+doc['id'])
        for view in [doc,*doc.get('versions',[])]:
            for field in ('ingredients','steps','variations'):
                for row in view.get(field,[]):
                    if not row['segments'] or set(row['segments'])-known:
                        raise ValueError('Trace without a source in '+doc['id'])
    if set(completion)-applied:
        raise ValueError('Unmatched completion edits: '+str(set(completion)-applied))
    used_slugs={d['id'] for d in book['recipes']+book['ephemera'] if not d.get('production')}
    aliases={}
    for doc in book['recipes']+book['ephemera']:
        if not doc.get('production'):continue
        legacy=doc['id']
        base=slugify(doc['title'])
        slug=base
        n=2
        while slug in used_slugs:
            slug=f'{base}-{n}'
            n+=1
        used_slugs.add(slug)
        doc['legacy_id']=legacy
        doc['id']=slug
        if legacy!=slug:
            aliases[legacy]=slug
    for old, target in config.get('aliases',{}).items():
        if old in used_slugs or old in aliases or target not in aliases:
            raise ValueError('Invalid recipe alias '+old)
        aliases[old]=aliases[target]
    book['aliases']=aliases
    book['catalog_sources']=extra_sources
    book['batches']['production-drafts']=len(production)
    pages.update(production)

def make(book,i,title,lines,keys,notes_for,archival,card_edits,suffix=''):
    card=card_edits.get(i,{})
    kind=card.get('category') or category(title)
    status='archive record' if archival else 'production draft'
    historical=(kind=='Preserves' or bool(re.search(r'salt rising|salt risin\b|pepperoni and hot|peppers.*(?:weiners|wieners)|hot stuff peppers',title,re.I)))
    cooking_lines=[s for s in lines if '-v' in s['id']] if i=='0526' else lines
    ing,steps=cooking_rows(cooking_lines,'ZUCCHINI BARS' if i=='0526' else title,i,card_edits) if not archival else ([],[])
    if historical:
        steps=[]
        status='historical'
    doc=dict(id='img-'+i+suffix,title=title,category=kind,original=lines,photo_ids=list(keys),
             ingredients=ing,steps=steps,variations=[],notes={},sources=[],status=status,story='',
             production=True)
    if i=='0704':
        doc['credit']='PA Preston · named on the card'
    notes_for(doc,keys)
    if card.get('yield'):
        doc['yield']=card['yield']
    if card.get('note'):
        doc['notes']['card-note']=dict(kind='Card note',text=card['note'],sources=[])
    incomplete=card.get('incomplete')
    if not archival and not historical and (incomplete or not ing or not steps):
        doc['notes']['incomplete']=dict(kind='Incomplete source',text=incomplete or 'Some ingredients or directions are missing from the available transcription. Read the original cards before cooking.',sources=[])
    book['ephemera' if archival else 'recipes'].append(doc)
    return doc
