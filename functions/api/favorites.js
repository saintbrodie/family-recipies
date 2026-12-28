const cookieName = '__Host-family-favorites';
const recipeId = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const hex = bytes => Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
const schema = new WeakMap();

function initialize(db) {
 if (!schema.has(db)) {
  const creating = db.prepare(
   'CREATE TABLE IF NOT EXISTS family_favorites (recipe TEXT NOT NULL, voter TEXT NOT NULL, PRIMARY KEY (recipe, voter))'
  ).run().catch(error => {
   schema.delete(db);
   throw error;
  });
  schema.set(db, creating);
 }
 return schema.get(db);
}

function respond(data, status = 200, headers = {}) {
 return Response.json(data, {
  status, headers: {'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', ...headers}
 });
}

async function voteFrom(request) {
 const reader = request.body?.getReader();
 const buffer = new Uint8Array(1024);
 let length = 0;
 try {
  if (!reader) return null;
  for (;;) {
   const {done, value} = await reader.read();
   if (done) break;
   if (length + value.length > buffer.length) return null;
   buffer.set(value, length);
   length += value.length;
  }
  const vote = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(buffer.subarray(0, length)));
  if (typeof vote?.recipe === 'string' && vote.recipe.length < 150 &&
      recipeId.test(vote.recipe) && typeof vote.selected === 'boolean') return vote;
  return null;
 } catch {
  return null;
 } finally {
  await reader?.cancel();
 }
}

export async function onRequest({request, env}) {
 if (!env.FAMILY_NOTES) return respond({error: 'Family favorites are unavailable.'}, 503);
 if (request.method !== 'GET' && request.method !== 'PUT') return respond({}, 405, {Allow: 'GET, PUT'});
 const url = new URL(request.url);
 const prefix = cookieName + '=';
 const cookie = request.headers.get('Cookie')?.split(';').map(value => value.trim())
  .find(value => value.startsWith(prefix))?.slice(prefix.length);
 let token = /^[a-f0-9]{64}$/.test(cookie || '') ? cookie : '';
 const headers = {};
 if (!token && request.method === 'GET' && url.searchParams.has('voter')) {
  token = hex(crypto.getRandomValues(new Uint8Array(32)));
  headers['Set-Cookie'] = `${prefix}${token}; Path=/; Max-Age=31536000; HttpOnly; Secure; SameSite=Strict`;
 }
 const voter = token ? hex(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token)))) : '';
 const db = env.FAMILY_NOTES;
 try {
  await initialize(db);
  if (request.method === 'PUT') {
   if (request.headers.get('Origin') !== url.origin ||
       request.headers.get('Content-Type')?.split(';')[0] !== 'application/json')
    return respond({error: 'Open the recipe to vote.'}, 403);
   if (!token) return respond({error: 'Allow cookies to mark a family favorite.'}, 403);
   const vote = await voteFrom(request);
   if (!vote) return respond({error: 'Choose a recipe to vote for.'}, 400);
   const page = await env.ASSETS.fetch(new URL('/recipes/' + vote.recipe, url));
   if (!page.ok || !(await page.text()).includes(`<article id="${vote.recipe}" class="recipe-page"`))
    return respond({error: 'Recipe not found.'}, 404);
   const sql = vote.selected
    ? 'INSERT INTO family_favorites (recipe, voter) VALUES (?, ?) ON CONFLICT DO NOTHING'
    : 'DELETE FROM family_favorites WHERE recipe = ? AND voter = ?';
   await db.prepare(sql).bind(vote.recipe, voter).run();
  }
  const {results} = await db.prepare(
   'SELECT recipe, COUNT(*) AS votes, MAX(voter = ?) AS selected FROM family_favorites GROUP BY recipe'
  ).bind(voter).all();
  return respond({counts: Object.fromEntries(results.map(row => [row.recipe, row.votes])),
   selected: results.filter(row => row.selected).map(row => row.recipe)}, 200, headers);
 } catch {
  return respond({error: 'Family favorites are unavailable. Try again shortly.'}, 503);
 }
}
