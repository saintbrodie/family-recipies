"""Screen the private cooking catalog and record evidence for later review."""
import argparse
from collections import Counter
import re

from references import read, save


EXTRA_MEASURE = re.compile(
    r'\b\d+\s+(?:cups?|tbsp|tsp|tablespoons?|teaspoons?|oz|lb|eggs?)\b'
    r'|[¼½¾⅓⅔⅛⅜⅝⅞]\s*(?:cups?|tsp|tbsp|oz)\b',
    re.I,
)
JOINED_MEASURE = re.compile(r'(?:\s[-–&+,]\s|\band\b|\bplus\b|\bthen\b)', re.I)
UNCLEAR = re.compile(r'\[(?:unclear|ingredient unclear|illegible|clipped|overwritten)\]', re.I)


def screen(recipe):
    issues = Counter()
    ingredients = recipe['ingredients']
    steps = recipe['steps']
    if recipe['status'] != 'historical':
        if not ingredients or not steps or 'incomplete' in recipe['notes']:
            issues['incomplete cooking draft'] += 1
        if recipe.get('cooking_review') == 'needs clarification':
            issues['clarification needed'] += 1
    for row in ingredients:
        if UNCLEAR.search(row['item']):
            issues['unclear ingredient reading'] += 1
        if row['quantity'] and EXTRA_MEASURE.search(row['item']) and JOINED_MEASURE.search(row['item']):
            issues['possible ingredients sharing a row'] += 1
        if re.match(r'^["“”″]+\s', row['item']):
            issues['unit written with ditto marks'] += 1
    for row in steps:
        if UNCLEAR.search(row['text']):
            issues['unclear direction reading'] += 1
        if len(row['text']) > 280:
            issues['long direction'] += 1
    return dict(issues)


def audit(before, after, review):
    prior = {recipe['id']: recipe for recipe in before['recipes']}
    entries = []
    for recipe in after['recipes']:
        key = recipe['id']
        old = prior[key]
        patch = review['recipes'].get(key, {})
        flags = screen(recipe)
        edited = [
            field for field in ('ingredients', 'steps', 'variations', 'notes', 'yield')
            if old.get(field) != recipe.get(field)
        ]
        lines = {row['id']: row for row in recipe['original']}
        whole_photo_rows = sum(
            all(lines.get(ref, {}).get('box') == [0, 0, 1, 1] for ref in row['segments'])
            for row in recipe['ingredients'] + recipe['steps']
        )
        status = recipe.get('cooking_review')
        if not status:
            status = 'partly reviewed' if patch else 'screened'
        entries.append(dict(
            id=key, title=recipe['title'], photos=recipe['photo_ids'],
            alternate_copies=bool(recipe.get('duplicate_photos') or recipe.get('versions')),
            status=status, initial_flags=screen(old), remaining_flags=flags,
            changed_fields=edited,
            regions_revised=sorted(patch.get('regions', {})),
            whole_photo_rows=whole_photo_rows,
            source_revisions={photo: after['photos'][photo]['revision']
                              for photo in recipe['photo_ids']},
        ))
    return dict(
        editor=review['reviewer'],
        method='Catalog screening, targeted source photo review, and comparison of cached Apple Vision, Gemma and Qwen readings. Screening flags require interpretation.',
        counts=dict(Counter(row['status'] for row in entries)),
        recipes=entries,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', help='Private catalog JSON at the start of the review')
    parser.add_argument('report', help='Path for the private audit JSON')
    args = parser.parse_args()
    report = audit(read(args.before), read('exports/private/recipes.json'),
                   read('data/production/cooking-review.json'))
    save(args.report, report)
    print(len(report['recipes']), 'recipes screened.', report['counts'])


if __name__ == '__main__':
    main()
