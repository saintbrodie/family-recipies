"""Revision suggestions and favorites for the local family reader."""
import re
from pathlib import Path

from common import read, save

FILE = Path('data/family-feedback.json')
RECIPES = Path('exports/private/recipes')
REDIRECTS = RECIPES.parent / '_redirects'
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
UUID = re.compile(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}')
FIELDS = {'contributor': 120, 'writer': 120, 'credit': 120, 'context': 4000}


def recipe_aliases():
    if not REDIRECTS.is_file():
        return {}
    aliases = {}
    for line in REDIRECTS.read_text().splitlines():
        match = re.fullmatch(r'/recipes/([a-z0-9-]+) /recipes/([a-z0-9-]+) 301', line)
        if match:
            aliases[match[1]] = match[2]
    return aliases


def load(aliases=None):
    if aliases is None:
        aliases = recipe_aliases()
    state = read(FILE) if FILE.is_file() else {'favorites': [], 'notes': {}, 'received': []}
    state['favorites'] = sorted({aliases.get(recipe, recipe) for recipe in state['favorites']})
    received = [{**note, 'recipe': aliases.get(note['recipe'], note['recipe'])} for note in state['received']]
    known = {note['id'] for note in received}
    notes = {}
    for recipe, note in sorted(state['notes'].items(), key=lambda entry: entry[0] in aliases):
        target = aliases.get(recipe, recipe)
        note = {**note, 'recipe': target}
        if target not in notes:
            notes[target] = note
        elif note['id'] != notes[target]['id'] and note['id'] not in known:
            received.append(note)
            known.add(note['id'])
    return dict(favorites=state['favorites'], notes=notes, received=received)


def valid_recipe(recipe):
    return isinstance(recipe, str) and len(recipe) < 150 and SLUG.fullmatch(recipe)


def clean_note(note):
    if not isinstance(note, dict) or not valid_recipe(note.get('recipe')):
        raise ValueError('Invalid recipe in the revision note.')
    if not isinstance(note.get('id'), str) or not UUID.fullmatch(note['id']):
        raise ValueError('Invalid revision note ID.')
    cleaned = {key: note[key] for key in ('id', 'recipe')}
    for field, limit in FIELDS.items():
        value = note.get(field)
        if not isinstance(value, str) or len(value.encode('utf-16-le')) > limit * 2:
            raise ValueError(f'Invalid {field} in the revision note.')
        cleaned[field] = value.strip()
    if not any(cleaned[field] for field in ('writer', 'credit', 'context')):
        raise ValueError('Add a writer, recipe contributor, or note.')
    return cleaned


def update(change):
    aliases = recipe_aliases()
    state = load(aliases)
    if change['type'] == 'favorite':
        recipe = change.get('recipe')
        if not valid_recipe(recipe):
            raise ValueError('Unknown recipe.')
        recipe = aliases.get(recipe, recipe)
        if not (RECIPES / (recipe + '.html')).is_file():
            raise ValueError('Unknown recipe.')
        if not isinstance(change.get('selected'), bool):
            raise ValueError('Invalid favorite selection.')
        favorites = set(state['favorites'])
        if change['selected']:
            favorites.add(recipe)
        else:
            favorites.discard(recipe)
        state['favorites'] = sorted(favorites)
    elif change['type'] == 'note':
        note = clean_note(change.get('note'))
        note['recipe'] = aliases.get(note['recipe'], note['recipe'])
        if not (RECIPES / (note['recipe'] + '.html')).is_file():
            raise ValueError('Unknown recipe.')
        state['notes'][note['recipe']] = note
    elif change['type'] == 'import':
        if not isinstance(change.get('notes'), list) or not isinstance(change.get('favorites'), list):
            raise ValueError('Invalid revision notes file.')
        favorites = set(state['favorites'])
        for recipe in change['favorites']:
            if not valid_recipe(recipe):
                raise ValueError('Invalid recipe in favorites.')
            recipe = aliases.get(recipe, recipe)
            if (RECIPES / (recipe + '.html')).is_file():
                favorites.add(recipe)
        state['favorites'] = sorted(favorites)
        known = {note['id'] for note in [*state['notes'].values(), *state['received']]}
        for item in change['notes']:
            note = clean_note(item)
            note['recipe'] = aliases.get(note['recipe'], note['recipe'])
            if note['id'] not in known:
                state['received'].append(note)
                known.add(note['id'])
    else:
        raise ValueError('Unknown feedback action.')
    save(FILE, state)
    return state
