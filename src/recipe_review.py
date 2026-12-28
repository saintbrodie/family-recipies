"""Apply source-linked editorial decisions to the private cooking edition."""
from pathlib import Path

from references import read


def apply_copyedit(book, companions, bibliography):
    path = Path('data/production/recipe-copyedit.json')
    if not path.is_file():
        return
    edition = read(path)
    recipes = {doc['id']: doc for doc in book['recipes']}
    bibliography.update(edition.get('sources', {}))
    for slug, edit in edition['recipes'].items():
        doc = recipes[slug]
        if 'title' in edit:
            doc['source_title'] = edit.get('source_title', doc['title'])
            doc['title'] = edit['title']
        if 'yield' in edit:
            doc['yield'] = edit['yield']
        archived_sources = set()
        for name in edit.get('archive_notes', []):
            note = doc['notes'].pop(name)
            doc.setdefault('reading_notes', {})[name] = note
            archived_sources.update(note['sources'])
        for name, note in edit.get('notes', {}).items():
            doc['notes'][name] = note
            for key in note['sources']:
                if key not in bibliography:
                    raise ValueError(f'Missing copyedit citation for {slug}: {key}')
                if key not in doc['sources']:
                    doc['sources'].append(key)
        active_sources = {key for note in doc['notes'].values() for key in note['sources']}
        doc['sources'] = [key for key in doc['sources'] if key not in archived_sources - active_sources]
        available = {line['id'] for line in doc['original']}
        for photo in doc.get('related', []):
            available.update(line['id'] for line in companions[photo]['segments'])
        by_photo = {version['photo_ids'][0]: version for version in doc.get('versions', [])}
        views = [(doc, edit)]
        views += [(by_photo[photo], patch) for photo, patch in edit.get('versions', {}).items()]
        for view, patch in views:
            for field in ('ingredients', 'steps', 'variations'):
                if field not in patch:
                    continue
                for row in patch[field]:
                    refs = row['segments']
                    if not refs or set(refs) - available or ('note' in row and row['note'] not in doc['notes']):
                        raise ValueError(f'Invalid copyedited {field} in {slug}')
                view[field] = patch[field]
            if view is not doc and 'title' in patch:
                view['title'] = patch['title']
        for view in [doc, *doc.get('versions', [])]:
            for field in ('ingredients', 'steps', 'variations'):
                for row in view.get(field, []):
                    if 'note' in row and row['note'] not in doc['notes']:
                        raise ValueError(f'Missing {field} note in {slug}: {row["note"]}')


def apply_cooking_review(book, companions, bibliography):
    path = Path('data/production/cooking-review.json')
    if not path.is_file():
        return
    review = read(path)
    for code, source in review['sources'].items():
        if code in bibliography and bibliography[code] != source:
            raise ValueError(f'Conflicting citation {code}')
        bibliography[code] = source
    recipes = {recipe['id']: recipe for recipe in book['recipes']}
    for recipe_id, patch in review['recipes'].items():
        recipe = recipes[recipe_id]
        for name in patch.get('replace_notes', []):
            recipe['notes'].pop(name, None)
        recipe['notes'].update(patch.get('notes', {}))
        for name in patch.get('notes', {}):
            for citation in recipe['notes'][name]['sources']:
                if citation not in bibliography:
                    raise ValueError(f'Missing citation for {recipe_id}: {citation}')
                if citation not in recipe['sources']:
                    recipe['sources'].append(citation)

        own_lines = {line['id']: line for line in recipe['original']}
        available = set(own_lines)
        for photo in recipe.get('related', []):
            available.update(line['id'] for line in companions[photo]['segments'])
        for key, box in patch.get('regions', {}).items():
            x, y, width, height = box
            if not (0 <= x < x + width <= 1.000001 and 0 <= y < y + height <= 1.000001):
                raise ValueError(f'Invalid review region {key}')
            own_lines[key] = dict(own_lines[key], box=box)
        if patch.get('regions'):
            recipe['original'] = [own_lines[line['id']] for line in recipe['original']]

        for field in ('ingredients', 'steps', 'variations'):
            if field not in patch:
                continue
            for row in patch[field]:
                refs = row['segments']
                if not refs or len(refs) != len(set(refs)) or set(refs) - available:
                    raise ValueError(f'Invalid {field} source in {recipe_id}')
                if 'note' in row and row['note'] not in recipe['notes']:
                    raise ValueError(f'Invalid {field} note in {recipe_id}')
            recipe[field] = patch[field]
        if 'yield' in patch:
            recipe['yield'] = patch['yield']
        outcome = patch.get('outcome')
        if 'adaptation' in patch:
            if not recipe['ingredients'] or not recipe['steps']:
                raise ValueError(f'Incomplete adaptation for {recipe_id}')
            recipe['adaptation'] = patch['adaptation']
        if outcome == 'ready':
            if recipe['status'] == 'historical' or not recipe['ingredients'] or not recipe['steps']:
                raise ValueError(f'Cooking directions missing for {recipe_id}')
            recipe['notes'].pop('incomplete', None)
            if recipe.get('completion_status') == 'open':
                recipe['completion_status'] = 'reviewed'
            recipe['status'] = 'reviewed cooking draft'
        elif outcome in ('historical only', 'historical with cooking option'):
            recipe['status'] = 'historical'
            if 'adaptation' not in recipe:
                recipe['steps'] = []
        if outcome:
            recipe['cooking_review'] = outcome
