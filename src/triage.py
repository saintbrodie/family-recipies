"""Rank review exceptions using saved visual readings and keep a small starter batch."""
import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from references import critical, digest, ids, original, read, review_ids, save
from score_pilot import normalize
from validate_pipeline import numbers

ROOT = Path('data/production')
OUTPUT = ROOT/'triage.json'
BATCH_SIZE = 12
NUMBER = r'(?:\d+\s+)?\d+\s*/\s*\d+|\d+(?:\.\d+)?'
UNIT = r'(?:cups?|tablespoons?|tbsp|tbs|tbl|teaspoons?|tsp|minutes?|mins?|hours?|hrs?|ounces?|oz|pounds?|lbs?|grams?|kg|degrees?|°[fc]?|c\b|t\b)'
MEASURE = re.compile(rf'({NUMBER})\s*({UNIT})(?![a-z])')
UNREADABLE = re.compile(r'\[(?:\?|illegible|unreadable|clipped)',re.I)
TIME = re.compile(r'°|\b(?:mins?|minutes?|hrs?|hours?|degrees?)\b')

def lines_for(alias,photo):
    for folder in ('retries','readings'):
        path = ROOT/folder/f'{alias}-{photo}.json'
        if path.is_file():
            record = read(path)
            if record['schema_valid']:
                return [t for t in json.loads(record['text'])['lines'] if t.strip()]
    return []

def tidy(text):
    text = normalize(text)
    text = re.sub(r'(\d)\s*[-–]\s*(\d+/\d+)',r'\1 \2',text)
    text = re.sub(r'\b(tablespoons?|tbsp|tbs|tbl)\b\.?',' tbsp ',text)
    text = re.sub(r'\b(teaspoons?|tsp)\b\.?',' tsp ',text)
    text = re.sub(r'\b(cups?|c\.)\b',' cup ',text)
    text = re.sub(r'\b(hrs?|hours?)\b\.?',' hour ',text)
    text = re.sub(r'\b(mins?|minutes?)\b\.?',' minute ',text)
    return ' '.join(text.split())

def facts(text):
    return [re.sub(r'\s*/\s*','/',item) for item in numbers(tidy(text))]

def context(text):
    return ' '.join(re.findall(r'[a-z]+',re.sub(NUMBER,' ',tidy(text))))

def analyze(page, primary, alternate):
    rows = page['segments']
    checks = []
    reasons = []
    uncertain = page['source'].get('uncertain_orientation',False)
    if uncertain:
        reasons.append('Uncertain rotation or very little readable text')
    if not primary or not alternate:
        reasons.append('Only one model returned a complete reading')
    if len(primary) and len(alternate):
        baseline = '\n'.join(primary)
        comparison = '\n'.join(alternate)
        main_numbers, other_numbers = Counter(facts(baseline)),Counter(facts(comparison))
        remaining_main, remaining_other = main_numbers-other_numbers, other_numbers-main_numbers
        main_contexts = [context(s['text']) for s in rows]
        pairs = [(t,context(t),facts(t)) for t in alternate if facts(t)]
        used = set()
        for s,words in zip(rows,main_contexts):
            text = s['text']
            values = facts(text)
            strong = MEASURE.search(tidy(text)) or any('/' in value for value in values)
            if not (critical(s) and values and strong and len(words)>=3):
                continue
            # Per-line context distinguishes repeated amounts on different ingredients.
            ranked = sorted(((SequenceMatcher(None,words,other_words,autojunk=False).ratio(),t,nums)
                             for t,other_words,nums in pairs),reverse=True)
            if ranked:
                match,text2,values2 = ranked[0]
                same = any(score>=.85 and nums==values for score,_,nums in ranked)
                distinct = main_numbers != other_numbers or match>=.96
                recognized = MEASURE.search(tidy(text2)) or any('/' in v for v in values2)
                if match>=.73 and not same and distinct and recognized and values!=values2 and tidy(text2) not in used:
                    used.add(tidy(text2))
                    level = 8 if TIME.search(tidy(text)+' '+tidy(text2)) else 7 if any('/' in v for v in values+values2) else 5
                    checks.append(dict(line=s['id'],original=text,alternate=text2,reason='Conflicting amounts or cooking values',level=level))
            if any(remaining_main[v] for v in values) and not any(c['line']==s['id'] for c in checks) and not any(candidate==values for _,_,candidate in ranked[:1]):
                checks.append(dict(line=s['id'],original=text,alternate='',reason='Amount appears in only one reading',level=4))
        # Extra measurements may come from a facing recipe or from a missing line.
        if sum(remaining_other.values())>=2:
            reasons.append('Second reader found additional numbers. Check for omitted lines or nearby text.')
    for s in rows:
        if UNREADABLE.search(s['text']) and critical(s) and not any(c['line']==s['id'] for c in checks):
            checks.append(dict(line=s['id'],original=s['text'],alternate='',reason='Unclear text in a cooking line',level=4))
    if primary and alternate:
        a,b = [re.findall(r'\w+',tidy(' '.join(lines))) for lines in (primary,alternate)]
        coverage = SequenceMatcher(None,a,b,autojunk=False).ratio()
        if coverage < .65 and min(len(a),len(b))+12 < max(len(a),len(b)):
            reasons.append('Readers captured different amounts of text')
    checks.sort(key=lambda c:-c['level'])
    priority = (2*uncertain+4*(not primary or not alternate)+len(reasons)
                +sum(c['level'] for c in checks[:3])+2*bool(checks))
    return dict(photo=page['id'], reasons=reasons, checks=checks, priority=priority)

def generate():
    models = read('benchmarks/validation.json')['config']
    entries = {}
    for photo in review_ids():
        if photo in ids:
            continue
        entries[photo] = analyze(original(photo),lines_for(models['primary'],photo),lines_for(models['verification'],photo))
    ranked = sorted(entries.values(),key=lambda p:(-p['priority'],p['photo']))
    # A few spot checks from the rest can expose mistakes both readers share.
    eligible = [p for p in ranked if p['priority']>=1]
    examples = []
    for phrase in ('Uncertain rotation','Only one model'):
        entry = next((p for p in eligible if any(r.startswith(phrase) for r in p['reasons'])),None)
        if entry and entry not in examples:
            examples.append(entry)
    limit = BATCH_SIZE-2
    priority = [p for p in eligible if p not in examples][:limit-len(examples)]+examples
    pool = [p for p in ranked if p['priority']==0] or ranked[len(priority):]
    sample = sorted(pool,key=lambda p:digest(['family-review-spot-v1',p['photo']]))[:2]
    starter = [p['photo'] for p in priority+sample]
    for p in sample:
        p['spot_check'] = True
        page = original(p['photo'])
        line = next((s for s in page['segments'] if MEASURE.search(tidy(s['text']))),None)
        if line:
            p['checks'].append(dict(line=line['id'],original=line['text'],alternate='',
                                    reason='Spot-check this amount against the photo',level=0))
    result = dict(entries=entries,starter=starter,ranked=[p['photo'] for p in eligible])
    result['version'] = digest(result)[:16]
    save(OUTPUT,result)
    print(len(entries),'photos,',len(eligible),'routed exceptions,',sum(len(p['checks']) for p in ranked),'line conflicts')
    for p in priority+sample:
        print(p['photo'],p['priority'],p['reasons'],[(x['original'],x['alternate']) for x in p['checks'][:3]])

if __name__=='__main__':
    generate()
