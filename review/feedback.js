'use strict';

const feedback = (() => {
 const key = 'fairmont-feedback-v1';
 const local = location.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(location.hostname) &&
  location.pathname.startsWith('/family/');
 const hosted = location.protocol === 'https:';
 const endpoint = '/family/api/feedback';
 const empty = () => ({favorites: [], notes: {}, received: []});
 const fields = {contributor: 120, writer: 120, credit: 120, context: 4000};
 const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
 const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
 let aliases = {};
 const setAliases = mapping => { aliases = mapping; };
 const recipeId = id => Object.hasOwn(aliases, id) ? aliases[id] : id;
 const canonicalNote = note => ({...note, recipe: recipeId(note.recipe)});

 function canonicalState(state) {
  const received = state.received.map(canonicalNote);
  const known = new Set(received.map(note => note.id));
  const notes = new Map();
  const entries = Object.entries(state.notes).sort(([a], [b]) =>
   Number(a !== recipeId(a)) - Number(b !== recipeId(b)));
  for (const [id, saved] of entries) {
   const recipe = recipeId(id);
   const note = canonicalNote(saved);
   if (!notes.has(recipe)) notes.set(recipe, note);
   else if (notes.get(recipe).id !== note.id && !known.has(note.id)) {
    received.push(note);
    known.add(note.id);
   }
  }
  return {favorites: [...new Set(state.favorites.map(recipeId))], notes: Object.fromEntries(notes), received};
 }

 function validNote(note) {
  return note && typeof note.id === 'string' && uuid.test(note.id) &&
   typeof note.recipe === 'string' && slug.test(note.recipe) &&
   Object.entries(fields).every(([field, max]) => typeof note[field] === 'string' && note[field].length <= max) &&
   [note.writer, note.credit, note.context].some(value => value.trim());
 }

 async function request(change) {
  const response = await fetch(endpoint, change ? {
   method: 'POST', headers: {'Content-Type': 'application/json', 'X-Family-Feedback': '1'},
   body: JSON.stringify(change)
  } : undefined);
  if (response.ok) return response.json();
  const body = await response.json().catch(() => ({}));
  throw Error(body.error || 'Could not save to the local archive.');
 }

 async function load() {
  return local ? request() : canonicalState(JSON.parse(localStorage.getItem(key)) || empty());
 }

 async function hostedNote(recipe, change) {
  const headers = {'X-Family-Note': '1'};
  if (change) headers['Content-Type'] = 'application/json';
  const response = await fetch('/api/family-note/' + encodeURIComponent(recipe), {
   cache: 'no-store', headers, method: change ? 'POST' : 'GET',
   body: change ? JSON.stringify(change) : undefined
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok || !Object.hasOwn(body, 'note')) {
   throw Error(body.error || 'Could not reach the family archive. Please try again.');
  }
  return body.note;
 }

 async function familyFavorites({voter = false, vote} = {}) {
  const path = '/api/favorites' + (voter ? '?voter=1' : '');
  const response = await fetch(path, vote ? {
   method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(vote)
  } : {cache: 'no-store'});
  const body = await response.json().catch(() => ({}));
  if (!response.ok || !body.counts || !Array.isArray(body.selected))
   throw Error(body.error || 'Family favorites are unavailable.');
  return body;
 }

 async function update(change) {
  if (local) return request(change);
  const state = await load();
  if (change.type === 'favorite') {
   const favorites = new Set(state.favorites);
   if (change.selected) favorites.add(change.recipe);
   else favorites.delete(change.recipe);
   state.favorites = [...favorites];
  } else if (change.type === 'note') {
   state.notes[change.note.recipe] = change.note;
  } else if (change.type === 'import') {
   const known = new Set([...Object.values(state.notes), ...state.received].map(n => n.id));
   for (const note of change.notes) {
    if (known.has(note.id)) continue;
    state.received.push(canonicalNote(note));
    known.add(note.id);
   }
   state.favorites = [...new Set([...state.favorites, ...change.favorites.map(recipeId)])];
  }
  localStorage.setItem(key, JSON.stringify(state));
  return state;
 }

 function download(notes, name, favorites) {
  const url = URL.createObjectURL(new Blob([JSON.stringify({version: 1, notes, favorites}, null, 2)], {type: 'application/json'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = name + '.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
 }

 function readFile(data) {
  const file = JSON.parse(data);
  if (file?.version !== 1 || !Array.isArray(file.notes) || !file.notes.every(validNote) ||
      (file.favorites !== undefined && (!Array.isArray(file.favorites) ||
       !file.favorites.every(id => typeof id === 'string' && id.length < 150 && slug.test(id)))))
   throw Error('Choose a revision note downloaded from the recipe site.');
  return {notes: file.notes.map(canonicalNote), favorites: (file.favorites || []).map(recipeId)};
 }

 return {load, update, local, hosted, hostedNote, familyFavorites, download, readFile, empty, setAliases};
})();

(() => {
 const sizeKey = 'fairmont-text-size';
 const btn = document.getElementById('text-size');
 function apply(large) {
  document.documentElement.classList.toggle('large-text', large);
  if (btn) {
   btn.setAttribute('aria-pressed', String(large));
   btn.innerHTML = '<span aria-hidden="true">Aa</span> ' + (large ? 'Normal text' : 'Larger text');
  }
 }
 let large = false;
 try { large = localStorage.getItem(sizeKey) === 'large'; } catch {}
 apply(large);
 if (btn) {
  btn.addEventListener('click', () => {
   large = !large;
   apply(large);
   try { localStorage.setItem(sizeKey, large ? 'large' : 'normal'); } catch {}
  });
 }
})();
