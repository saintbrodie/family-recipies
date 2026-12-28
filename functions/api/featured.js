import { editorDigest } from '../../config/featured-editor.js';

const cookieName = '__Host-featured-editor';
const tokenPattern = /^[a-f0-9]{64}$/;
const recipePattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const initialized = new WeakMap();

async function canEdit(token) {
 if (!tokenPattern.test(token || '')) return false;
 const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token)));
 let difference = 0;
 for (let i = 0; i < digest.length; i++) {
  difference |= digest[i] ^ parseInt(editorDigest.slice(i * 2, i * 2 + 2), 16);
 }
 return difference === 0;
}

function reply(data, status = 200, headers = {}) {
 return Response.json(data, {
  status, headers: {'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', ...headers}
 });
}

async function readSelection(request) {
 const reader = request.body?.getReader();
 if (!reader) return null;
 const decoder = new TextDecoder('utf-8', {fatal: true});
 let length = 0;
 let text = '';
 try {
  for (;;) {
   const {value, done} = await reader.read();
   if (done) break;
   length += value.length;
   if (length > 40_000) return null;
   text += decoder.decode(value, {stream: true});
  }
  const selection = JSON.parse(text + decoder.decode());
  if (!Number.isSafeInteger(selection?.revision) || selection.revision < 0 ||
      !Array.isArray(selection.recipes) ||
      new Set(selection.recipes).size !== selection.recipes.length ||
      !selection.recipes.every(id => typeof id === 'string' && id.length < 150 && recipePattern.test(id)))
   return null;
  return selection;
 } catch {
  return null;
 } finally {
  await reader.cancel();
 }
}

export async function onRequest({request, env}) {
 const db = env.FAMILY_NOTES;
 if (!db) return reply({error: 'Featured recipes are unavailable.'}, 503);
 const method = request.method;
 if (!['GET','POST','PUT'].includes(method)) return reply({}, 405, {Allow: 'GET, POST, PUT'});
 const url = new URL(request.url);
 if (method !== 'GET' && request.headers.get('Origin') !== url.origin)
  return reply({error: 'Open the recipe collection to edit featured recipes.'}, 403);
 const prefix = cookieName + '=';
 const cookie = request.headers.get('Cookie')?.split(';').map(value => value.trim())
  .find(value => value.startsWith(prefix))?.slice(prefix.length);
 const key = method === 'POST' ? request.headers.get('Authorization')?.match(/^Bearer ([a-f0-9]{64})$/)?.[1] : cookie;
 const editor = await canEdit(key);
 if (method !== 'GET' && !editor) return reply({error: 'Open the private editor shortcut again.'}, 403);
 const headers = {};
 if (method === 'POST') headers['Set-Cookie'] = `${prefix}${key}; Path=/; Max-Age=31536000; HttpOnly; Secure; SameSite=Strict`;

 try {
  if (!initialized.has(db)) {
   initialized.set(db, db.prepare(`
    CREATE TABLE IF NOT EXISTS featured_recipes (
     id INTEGER PRIMARY KEY CHECK (id = 1), recipes TEXT NOT NULL, revision INTEGER NOT NULL
    )`).run().catch(error => {
     initialized.delete(db);
     throw error;
    }));
  }
  await initialized.get(db);
  let current;
  if (method === 'PUT') {
   if (request.headers.get('Content-Type')?.split(';')[0] !== 'application/json')
    return reply({error: 'Choose recipes from the editor.'}, 400);
   const selection = await readSelection(request);
   if (!selection) return reply({error: 'Choose valid recipes and try again.'}, 400);
   const manifest = await env.ASSETS.fetch(new URL('/assets/recipe-ids.json', url));
   if (!manifest.ok) throw Error('Recipe list unavailable');
   const allowed = new Set(await manifest.json());
   if (selection.recipes.some(id => !allowed.has(id))) return reply({error: 'One of those recipes is unavailable.'}, 400);
   current = await db.prepare(`
    INSERT INTO featured_recipes (id, recipes, revision) VALUES (1, ?, 1)
    ON CONFLICT (id) DO UPDATE SET recipes = excluded.recipes, revision = featured_recipes.revision + 1
    WHERE featured_recipes.revision = ? RETURNING recipes, revision
   `).bind(JSON.stringify(selection.recipes), selection.revision).first();
   if (!current) return reply({error: 'Featured recipes changed. Reopen the editor to see the latest selection.'}, 409);
  } else {
   current = await db.prepare('SELECT recipes, revision FROM featured_recipes WHERE id = 1').first();
  }
  return reply({recipes: current ? JSON.parse(current.recipes) : [], revision: current?.revision ?? 0, canEdit: editor}, 200, headers);
 } catch {
  return reply({error: 'Featured recipes are unavailable. Try again shortly.'}, 503);
 }
}
