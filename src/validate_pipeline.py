"""Compare held-back pilot readings against the approved, frozen source wording."""
from pathlib import Path
import json, re, statistics
from common import cfg, ids, read, save, digest, sha
from score_pilot import distance, normalize, amounts, present, segment_phrases
from references import reading_copy

trial_pages = [i for i in ids if i not in cfg['trial']]
run_dir = Path('benchmarks/runs')

def numbers(text):
    return re.findall(r'(?<!\d)(?:\d+\s+)?\d+\s*/\s*\d+|\d+(?:\.\d+)?',normalize(text))

def validate_run():
    config = read('config/production.json')
    key = read('data/kitchen.json')['reference']
    frozen = read(f'benchmarks/frozen/{key}.json')
    if digest(frozen)[:16] != key or not all(page['approved'] for page in frozen):
        raise ValueError('Invalid frozen reference')
    results = {}
    provenance = {}
    for model in ['apple',config['primary'],config['verification']]:
        rows = []
        for page in frozen:
            i = page['id']
            if i not in trial_pages:
                continue
            reviewed = reading_copy(page)['segments']
            ref = normalize(' '.join(s['text'] for s in reviewed))
            phrases = [p for _,p in segment_phrases({'segments': reviewed}) if '[clipped]' not in p]
            if model == 'apple':
                record = read(f'cache/ocr/{i}.json')
                if record['image_hash'] != sha(f'archive/cleaned/{i}.jpg'):
                    raise ValueError(f'Stale Apple OCR {i}')
                lines = [s['text'] for s in record['lines']]
                valid = None
            else:
                from benchmark import input_image, prompt
                from hashlib import sha256
                record = read(run_dir/f'{model}-{i}.json')
                rerun = Path('benchmarks/validation-retries')/f'{model}-{i}.json'
                if not record['schema_valid'] and rerun.exists():
                    candidate = read(rerun)
                    if any(candidate['args'][k]!=record['args'][k] for k in ('model','fingerprint','engine','image','prompt')):
                        raise ValueError('Retry did not use the same model and photo')
                    if candidate['schema_valid']:
                        record = candidate
                if record['args']['image'] != sha256(input_image(i)).hexdigest() or record['args']['prompt'] != prompt:
                    raise ValueError(f'Stale {model} result for {i}')
                identity = {k:record['args'][k] for k in ('model','fingerprint','engine')}
                if provenance.setdefault(model,identity)!=identity:
                    raise ValueError(f'Model or runtime changed within validation for {model}')
                valid = record['schema_valid']
                lines = json.loads(record['text'])['lines'] if valid else []
            draft = normalize(' '.join(lines))
            rows.append(dict(photo=i, schema=valid, seconds=record['seconds'], stats=record.get('stats'),
                             token_limit=record.get('args',{}).get('max_tokens'),
                             chars=len(ref), char_edits=distance(ref,draft), words=len(ref.split()),
                             word_edits=distance(ref.split(),draft.split()), numbers=len(numbers(ref)),
                             number_edits=distance(numbers(ref),numbers(draft)),
                             fractions=sum('/' in n for n in numbers(ref)),
                             fraction_edits=distance([n for n in numbers(ref) if '/' in n],[n for n in numbers(draft) if '/' in n]),
                             phrases=len(phrases), matches=sum(present(amounts(draft),p) for p in phrases)))
        results[model] = rows
    primary = results[config['primary']]
    verifier = results[config['verification']]
    def rate(rows, key, total):
        return sum(r[key] for r in rows)/sum(r[total] for r in rows)
    gate = config['gate']
    passed = (all(sum(r['schema'] for r in rows)/len(rows)>=gate['min_schema_rate'] for rows in (primary,verifier))
              and rate(primary,'word_edits','words')<=gate['max_primary_word_error']
              and min(rate(rows,'number_edits','numbers') for rows in (primary,verifier))<=gate['max_best_number_error'])
    save('benchmarks/validation.json',dict(reference=key, ready_for_review_drafts=passed, config=config,
                                          models=provenance, pages=results))
    lines = ['# Local validation on 20 reviewed photos', '',
             'Eight reserved pilot pages are included. The four development photos are excluded.',
             'Image crops use the reviewed pilot geometry, so these scores do not measure automatic cropping.', '',
             '| Reader | Valid JSON | Character error | Word error | Number sequence error | Fraction sequence error | Amount phrases found | Median s | Min. available GiB |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for model, rows in results.items():
        schema = '—' if model=='apple' else f"{sum(r['schema'] for r in rows)}/{len(rows)}"
        memory = '—' if model=='apple' else f"{min(r['stats']['min_available'] for r in rows)/2**30:.1f}"
        lines.append(f"| {model} | {schema} | {rate(rows,'char_edits','chars'):.1%} | {rate(rows,'word_edits','words'):.1%} | "
                     f"{rate(rows,'number_edits','numbers'):.1%} | {rate(rows,'fraction_edits','fractions'):.1%} | "
                     f"{sum(r['matches'] for r in rows)}/{sum(r['phrases'] for r in rows)} | "
                     f"{statistics.median(r['seconds'] for r in rows):.2f} | {memory} |")
    retries = [(model,r['photo']) for model,rows in results.items() for r in rows if (r['token_limit'] or 0)>1800]
    if retries:
        lines.extend(['', 'Successful longer-output retries: '+', '.join(f'{m} {i}' for m,i in retries)+'. Initial readings are preserved.'])
    lines.extend(['', 'Ready for review drafts' if passed else 'Review-draft gate failed',
                  'Number and fraction edit rates count missing, extra and reordered values. Matching values can still be assigned to the wrong ingredient.',
                  'Critical measurements require source-image verification. Model agreement carries no approval authority.'])
    Path('benchmarks/VALIDATION.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines),flush=True)
    return passed

if __name__=='__main__':
    raise SystemExit(not validate_run())
