"""Locate transcript lines on the archive previews without editing the readings."""
import argparse
import json
import re
import subprocess
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from common import digest, read, save, sha
from score_pilot import normalize

REGIONS = Path('data/production/source-highlights.json')
CACHE = Path('cache/source-highlight-ocr')
LOOKALIKES = str.maketrans('аеорсухкмтвінѕј', 'aeopcyxkmtbihsj')


def box_for_line(box):
    x, y, width, height = box
    return (0 <= x < x + width <= 1.000001 and 0 <= y < y + height <= 1.000001
            and height <= .32 and width * height <= .24)


def match_text(text):
    text = unicodedata.normalize('NFKD', normalize(text).translate(LOOKALIKES))
    return re.sub('[^a-z0-9]', '', text)


def baseline(box):
    return box[1] + .55 * box[3]


def enclosing(boxes):
    x = min(box[0] for box in boxes)
    y = min(box[1] for box in boxes)
    right = max(box[0] + box[2] for box in boxes)
    bottom = max(box[1] + box[3] for box in boxes)
    return [x, y, right - x, bottom - y]


def text_rows(observations):
    rows = []
    observations = [dict(line, key=match_text(line['text'])) for line in observations
                    if box_for_line(line['box'])]
    for line in sorted(observations, key=lambda line: baseline(line['box'])):
        if not line['key']:
            continue
        box = line['box']
        if rows:
            heights = [entry['box'][3] for entry in rows[-1]]
            gap = baseline(box) - median(baseline(entry['box']) for entry in rows[-1])
            if gap <= max(.004, .63 * min(box[3], median(heights))):
                rows[-1].append(line)
                continue
        rows.append([line])
    return [sorted(row, key=lambda line: line['box'][0]) for row in rows]


def options_for(row):
    options = []
    for start, end in combinations(range(len(row) + 1), 2):
        entries = row[start:end]
        box = enclosing([entry['box'] for entry in entries])
        if box_for_line(box):
            options.append((''.join(entry['key'] for entry in entries), box))
    return options


def row_orders(rows):
    yield rows
    # Typeset clippings and some cards read down each column before moving right.
    for boundary in (.34, .46, .58, .70):
        left = [[entry for entry in row if entry['box'][0] + .5 * entry['box'][2] < boundary] for row in rows]
        right = [[entry for entry in row if entry['box'][0] + .5 * entry['box'][2] >= boundary] for row in rows]
        if sum(map(bool,left)) >= 3 and sum(map(bool,right)) >= 3:
            yield [row for row in left + right if row]


def align(lines, observations):
    """Order-constrained alignment, with a separate candidate for each span of a row."""
    keys = [match_text(line['text']) for line in lines]

    @lru_cache(maxsize=None)
    def similarity(key, candidate):
        if not key or min(len(key), len(candidate)) < 2:
            return 0
        matcher = SequenceMatcher(None, key, candidate, autojunk=False)
        if matcher.real_quick_ratio() < .46 or matcher.quick_ratio() < .46:
            return 0
        return matcher.ratio()

    best_score, best_matches = 0, {}
    for ordered in row_orders(text_rows(observations)):
        choices = [options_for(row) for row in ordered]
        n, m = len(keys), len(choices)
        tally = [[0.] * (m+1) for _ in range(n+1)]
        previous = [[None] * (m+1) for _ in range(n+1)]
        for i, key in enumerate(keys,1):
            for j, options in enumerate(choices,1):
                above, left = tally[i-1][j], tally[i][j-1]
                score, step = (above, (i-1,j,None)) if above >= left else (left, (i,j-1,None))
                rating, box = max(((similarity(key,text),box) for text,box in options),
                                  default=(0,None),key=lambda item:item[0])
                # Count a joined row as one source line even if Vision split it.
                match = tally[i-1][j-1] + rating - .43
                if rating >= .46 and match > score:
                    score, step = match, (i-1,j-1,(rating,box))
                tally[i][j], previous[i][j] = score, step
        if tally[n][m] <= best_score:
            continue
        best_score = tally[n][m]
        aligned = {}
        i,j = n,m
        while i and j:
            prior_i,prior_j,pick = previous[i][j]
            if pick is not None:
                rating, box = pick
                aligned[i-1] = (rating, box, j-1)
            i,j = prior_i,prior_j
        best_matches = aligned
    return best_matches


def locate(lines, observations):
    aligned = align(lines, observations)
    located = {}
    for index, (rating, box, row) in aligned.items():
        left, right = aligned.get(index-1), aligned.get(index+1)
        bracketed = (left and right and left[0] >= .64 and right[0] >= .64
                     and left[2] + 1 == row == right[2] - 1
                     and left[1][1] < box[1] < right[1][1])
        key = match_text(lines[index]['text'])
        threshold = .77 if len(key) <= 5 else .62
        if rating >= threshold or bracketed and rating >= .47:
            located[lines[index]['id']] = (rating, box)
    return located


def preview_path(photo):
    return Path('archive/previews', photo+'.jpg')


def preview_fingerprint(photo):
    return sha(preview_path(photo))


def source_lines(book):
    grouped = defaultdict(dict)
    for doc in book['recipes'] + book['ephemera']:
        for line in doc['original']:
            grouped[line['id'][:4]][line['id']] = line
    return grouped


def apply_highlights(book):
    if not REGIONS.is_file():
        return
    stored = read(REGIONS)
    for photo, lines in source_lines(book).items():
        entry = stored.get(photo)
        if not entry or entry['preview'] != preview_fingerprint(photo):
            continue
        for key, line in lines.items():
            highlight = entry['lines'].get(key)
            if (not highlight or highlight['text'] != digest(line['text']) or
                    box_for_line(line['box']) and highlight['method'] != 'visual'):
                continue
            if all(box_for_line(box) for box in highlight['boxes']):
                line['highlight'] = highlight['boxes']


def enhanced(photo):
    path = preview_path(photo)
    fingerprint = sha(path)
    checkpoint = CACHE / (photo+'.json')
    if checkpoint.is_file():
        saved = read(checkpoint)
        if saved['preview'] == fingerprint:
            return saved['lines']
    result = subprocess.run(['cache/vision-regions','--find-regions',str(path)],
                            check=True, capture_output=True, text=True)
    record = json.loads(result.stdout)
    record['preview'] = fingerprint
    save(checkpoint,record)
    return record['lines']


def gap_windows(lines, regions):
    anchors = {}
    for index,line in enumerate(lines):
        entry = regions.get(line['id'])
        if box_for_line(line['box']):
            anchors[index] = line['box']
        if entry and (entry['method']=='visual' or entry['score']>=.74):
            anchors[index] = enclosing(entry['boxes'])
    for index,line in enumerate(lines):
        if index in anchors or line['id'] in regions or len(match_text(line['text']))<4:
            continue
        before = [i for i in anchors if 0 < index-i <= 4]
        after = [i for i in anchors if 0 < i-index <= 4]
        if not before or not after:
            continue
        a,b = max(before),min(after)
        upper,lower = anchors[a],anchors[b]
        step = (baseline(lower)-baseline(upper))/(b-a)
        height = median([upper[3],lower[3]])
        if abs(upper[0]-lower[0])>.25 or not .7*height<=step<=min(.15,2.2*height):
            continue
        center = baseline(upper)+(index-a)*step
        yield index,center,step


def retry_gaps(photo, lines, regions, fingerprint):
    windows = list(gap_windows(lines,regions))
    if not windows:
        return
    with Image.open(preview_path(photo)) as source, TemporaryDirectory(dir=CACHE) as temporary:
        width,height = source.size
        crops, recipes = [], {}
        checkpoints = {}
        for index,center,step in windows:
            start = max(0,round(height*(center-.82*step)))
            end = min(height,round(height*(center+.82*step)))
            key = lines[index]['id']
            checkpoint = CACHE/f'{key}-{start}-{end}.json'
            entry = read(checkpoint) if checkpoint.is_file() else None
            if entry and entry['preview']==fingerprint:
                checkpoints[key] = entry['lines']
            else:
                path=Path(temporary,key+'.jpg')
                image=ImageOps.autocontrast(source.crop((0,start,width,end)).convert('L'),cutoff=.5)
                image.save(path,quality=94)
                crops.append(str(path))
            recipes[key] = (index,center,step,start/height,(end-start)/height,checkpoint)
        if crops:
            result = subprocess.run(['cache/vision-regions','--find-regions',*crops],check=True,capture_output=True,text=True)
            for record in map(json.loads,result.stdout.splitlines()):
                key = record['id']
                checkpoints[key] = record['lines']
                save(recipes[key][-1],dict(preview=fingerprint,lines=record['lines']))
        for key,(index,center,step,top,scale,_) in recipes.items():
            observations = []
            for observation in checkpoints.get(key,[]):
                x,y,w,h = observation['box']
                box = [x,top+y*scale,w,h*scale]
                if abs(baseline(box)-center)<=.58*step:
                    observations.append(dict(observation,box=box))
            match = locate([lines[index]],observations).get(key)
            threshold = .86 if len(match_text(lines[index]['text']))<=6 else .72
            if match and match[0]>=threshold:
                regions[key] = dict(text=digest(lines[index]['text']),boxes=[[round(v,5) for v in match[1]]],
                                    method='Apple Vision crop',score=round(match[0],3))


def build(photo, lines, previous, close_gaps):
    fingerprint = preview_fingerprint(photo)
    baseline_path = Path('cache/ocr', photo+'.json')
    passes = [read(baseline_path)['lines']] if baseline_path.is_file() else []
    passes.append(enhanced(photo))
    best = {}
    for observations in passes:
        for key,pick in locate(lines,observations).items():
            if key not in best or pick[0] > best[key][0]:
                best[key] = pick
    entry = previous.get(photo,{})
    preserved = entry.get('lines',{}) if entry.get('preview') == fingerprint else {}
    regions = {}
    for line in lines:
        key = line['id']
        stamp = digest(line['text'])
        saved = preserved.get(key)
        if (saved and saved['text'] == stamp and
                (saved['method'] == 'visual' or saved['method'] == 'Apple Vision crop' and not box_for_line(line['box']))):
            regions[key] = saved
        elif key in best and not box_for_line(line['box']):
            rating,box = best[key]
            regions[key] = dict(text=stamp, boxes=[[round(v,5) for v in box]], method='Apple Vision', score=round(rating,3))
    if close_gaps:
        retry_gaps(photo,lines,regions,fingerprint)
    return photo, dict(preview=fingerprint,lines=regions)


def main():
    from kitchen import compile_book

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--close-gaps',action='store_true',help='Reread poorly located lines between reliable matches.')
    parser.add_argument('photos', nargs='*', help='Photo IDs to process. Default is the full catalog.')
    args = parser.parse_args()
    grouped = source_lines(compile_book())
    previous = read(REGIONS) if REGIONS.is_file() else {}
    photos = args.photos or sorted(grouped)
    photos = [photo for photo in photos if any(not box_for_line(line['box']) for line in grouped[photo].values())]
    jobs = [(photo, sorted(grouped[photo].values(), key=lambda line: line['id']), previous, args.close_gaps) for photo in photos]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for index, (photo, entry) in enumerate(pool.map(lambda job: build(*job), jobs),1):
            previous[photo] = entry
            if index % 25 == 0:
                print(f'{index}/{len(photos)} photos aligned',flush=True)
    save(REGIONS,previous)
    print(f'{sum(len(entry["lines"]) for entry in previous.values())} refined source highlights')


if __name__ == '__main__':
    main()
