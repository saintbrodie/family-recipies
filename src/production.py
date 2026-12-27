"""Prepare and transcribe the remaining registered photos for local review."""
import fcntl
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps
import cv2 as cv
import numpy as np

from common import ids, read, save, sha
from images import crop
from references import critical, clean_text, validate
from score_pilot import normalize

WORK = Path('data/production')
RUNS = WORK/'readings'

def vision(*paths):
    result = subprocess.run(['cache/vision',*map(str,paths)],check=True,capture_output=True,text=True)
    records = {obj['id']:obj for obj in map(json.loads,result.stdout.splitlines())}
    if len(records)!=len(paths):
        raise RuntimeError('Apple Vision did not return all photos: '+result.stderr)
    return records

def clarity(record):
    return sum(min(len(re.findall(r'[a-zA-Z0-9]',line['text'])),55)*line['score']**2 for line in record['lines'])

def orientation_score(record):
    # Vision can read sideways text. Favor horizontal regions and observations
    # that advance down the frame in the order returned by the recognizer.
    rows = [line for line in record['lines'] if len(line['text'].strip())>=5]
    horizontal = [line for line in rows if line['box'][2]>line['box'][3]*1.5]
    vertical_order = [line['box'][1] for line in horizontal]
    steps = [b-a for a,b in zip(vertical_order,vertical_order[1:]) if abs(b-a)>.012]
    ascending = sum(step>0 for step in steps)/len(steps) if steps else .5
    return clarity({'lines':horizontal})*(.18+.82*ascending**2)

def prepare(i, expected):
    path = Path(f'photos/IMG_{i}.JPG')
    checkpoint = WORK/'preparation'/f'{i}.json'
    if sha(path) != expected:
        raise ValueError(f'Original changed: {i}')
    if checkpoint.exists():
        source = read(checkpoint)
        if source['source_sha256']!=expected or any(sha(file)!=fingerprint for file,fingerprint in source['derivatives'].items()):
            raise ValueError(f'Prepared files changed: {i}')
        return source

    with TemporaryDirectory(dir='cache') as tmp:
        paths = [Path(tmp)/f'{angle}.jpg' for angle in (0,90,180,270)]
        with Image.open(path) as original:
            base = ImageOps.exif_transpose(original).convert('RGB')
            base.thumbnail((1400,1400))
            for file in paths:
                base.rotate(int(file.stem),expand=True).save(file,quality=91)
        candidates = sorted(((orientation_score(record),int(angle)) for angle,record in vision(*paths).items()),reverse=True)

    score, angle = candidates[0]
    # An ambiguous rotation or crop stays in review. Keep the whole frame when
    # orientation is weak or the crop would cut into a detected text region.
    uncertain = score < 20 or candidates[1][0] >= score*.82
    source = crop(i,rotation=angle,preserve_frame=uncertain)
    clean = Path(f'archive/cleaned/{i}.jpg')
    ocr = vision(clean)[i]
    fallback = not uncertain and (clarity(ocr)<score*.78 or any(
        line['box'][0]<.005 or line['box'][1]<.005 or
        line['box'][0]+line['box'][2]>.995 or line['box'][1]+line['box'][3]>.995 for line in ocr['lines']))
    if fallback:
        source = crop(i,rotation=angle,preserve_frame=True)
        ocr = vision(clean)[i]
    ocr['image_hash'] = sha(clean)
    save(f'cache/ocr/{i}.json',ocr)
    source_image = Path(f'cache/source/{i}.jpg')
    with Image.open(path) as original:
        aligned = ImageOps.exif_transpose(original).convert('RGB').rotate(angle,expand=True)
        mat = np.array(source['cleaned_to_oriented_source'])
        raw = cv.warpPerspective(np.asarray(aligned),mat,tuple(source['size']),
                                 flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
        Image.fromarray(raw).save(source_image,quality=94)
    source.update(orientation_candidates=[list(candidate) for candidate in candidates], uncertain_orientation=uncertain, full_frame=uncertain or fallback)
    source['derivatives'] = {str(p):sha(p) for p in [clean,source_image,Path(f'archive/previews/{i}.jpg'),Path(f'cache/ocr/{i}.json')]}
    save(checkpoint,source)
    return source

def normalized_line(text):
    return re.sub(r'[^\w/°.]+',' ',normalize(clean_text(text))).strip()

def model_pass(alias,photos,models):
    environment = dict(os.environ,RECIPE_PHOTOS=' '.join(photos),RECIPE_RUN_DIR=str(RUNS),
                       RECIPE_VALIDATED_MODELS=json.dumps(models))
    subprocess.run(['bash','src/trial.sh',alias],env=environment,check=True)
    incomplete = [i for i in photos if not read(RUNS/f'{alias}-{i}.json')['schema_valid']]
    if incomplete:
        environment.update(RECIPE_PHOTOS=' '.join(incomplete),RECIPE_TOKEN_LIMIT='3200',
                           RECIPE_RUN_DIR=str(WORK/'retries'))
        subprocess.run(['bash','src/trial.sh',alias],env=environment,check=True)

def reading(alias,i):
    first = read(RUNS/f'{alias}-{i}.json')
    retry = WORK/'retries'/f'{alias}-{i}.json'
    if not first['schema_valid'] and retry.exists():
        second = read(retry)
        if second['schema_valid']:
            return second
    return first

def make_draft(i,source,config):
    target = Path(f'benchmarks/references/{i}.json')
    if target.exists():
        return
    ocr = read(f'cache/ocr/{i}.json')['lines']
    first, second = [reading(alias,i) for alias in (config['primary'],config['verification'])]
    readings = []
    for result in (first,second):
        readings.append([line for line in json.loads(result['text'])['lines'] if clean_text(line).strip()] if result['schema_valid'] else [])
    verified = {normalized_line(t) for t in readings[1]}
    text = readings[0] or readings[1] or [row['text'] for row in ocr] or ['[?]']
    boxes = {}
    for row in ocr:
        boxes.setdefault(normalized_line(row['text']),[]).append(row['box'])
    segments = []
    for pos, line in enumerate(text[:300],1):
        line = clean_text(line).strip()
        if not line:
            continue
        key = normalized_line(line)
        matches = boxes.get(key,[])
        box = matches[0] if len(matches)==1 else [0,0,1,1]
        x,y,w,h = box
        if not (0<=x<x+w<=1.000001 and 0<=y<y+h<=1.000001):
            box = [0,0,1,1]
        kind = 'note'
        segment = dict(id=f'{i}-{pos:02}',kind=kind,text=line,box=box,checked=False,
                       flagged=not readings[0] or key not in verified or box==[0,0,1,1] or '[?' in line)
        segment['critical'] = critical(segment)
        segments.append(segment)
    if not segments:
        segments.append(dict(id=f'{i}-01',kind='note',text='[?]',box=[0,0,1,1],checked=False,flagged=True,critical=False))
    primary_lines = {normalized_line(t) for t in text}
    alternate = [t for t in readings[1] if normalized_line(t) not in primary_lines]
    hint = 'Confirm card boundaries, line types and both sides before approval.'
    if alternate:
        hint = 'The second reading includes different lines. Check for omissions. '+hint
    if source['uncertain_orientation']:
        hint = 'Check rotation. '+hint
    reader = f"Local draft · {config['primary']} with {config['verification']} and Apple Vision"
    page = dict(id=i,title=f'IMG_{i}',kind='photo',hint=hint,comment='',segments=segments,revision=0,
                approved=False,source=source,reader=reader,split='production')
    validate(page,page.copy())
    save(WORK/'review-queue'/f'{i}.json',dict(photo=i,primary=first['cache'],verification=second['cache'],
                                            flagged=[s['id'] for s in segments if s['flagged']],
                                            critical=[s['id'] for s in segments if s['critical']], alternate_lines=alternate))
    save(target,page)

def run():
    WORK.mkdir(parents=True,exist_ok=True)
    with (WORK/'worker.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        config = read('config/production.json')
        report = read('benchmarks/validation.json')
        if not report['ready_for_review_drafts'] or report['config']!=config:
            raise ValueError('Production model assignments need a passing pilot validation')
        originals = {Path(r['file']).stem.removeprefix('IMG_'):r['sha256'] for r in read('archive/inventory.json')}
        photos = sorted(originals.keys()-set(ids))
        pending = [i for i in photos if not Path(f'benchmarks/references/{i}.json').exists()]
        print(f'{len(pending)} pending of {len(photos)} production photos',flush=True)
        # The first short batch produces reviewable output before the long passes.
        offsets = [pending[:8],pending[8:]]
        for batch in offsets:
            if not batch:
                continue
            sources = {}
            for i in batch:
                sources[i] = prepare(i,originals[i])
                print(f'Prepared {i}',flush=True)
            for alias in (config['primary'],config['verification']):
                model_pass(alias,batch,report['models'])
            for i in batch:
                make_draft(i,sources[i],config)
                print(f'Review draft {i}',flush=True)
        print('Production passes complete',flush=True)

if __name__=='__main__':
    run()
