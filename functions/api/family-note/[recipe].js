const cookieName = '__Host-fairmont-notes';
const noteFields = 'contributor, context, writer, credit, revision';
const mergedNoteRecipes = {'broccoli-casserole': 'broccoli-casseroles'};

function reply(data, status = 200, extra = {}) {
 return Response.json(data, {
  status,
  headers: {'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', ...extra}
 });
}

function editorCookie(token) {
 return {'Set-Cookie': `${cookieName}=${token}; Path=/; Max-Age=31536000; HttpOnly; Secure; SameSite=Strict`};
}

function hex(bytes) {
 return Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
}

function editorToken(request) {
 const cookie = (request.headers.get('Cookie') || '').split(';').map(value => value.trim());
 const entry = cookie.find(value => value.startsWith(cookieName + '='));
 const token = entry?.slice(cookieName.length + 1);
 return /^[a-f0-9]{64}$/.test(token || '') ? token : null;
}

async function editorDigest(token) {
 const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token));
 return hex(new Uint8Array(hash));
}

async function readBody(request) {
 // The reader enforces the limit even when Content-Length is missing.
 const reader = request.body?.getReader();
 if (!reader) throw Error('Empty body');
 const decoder = new TextDecoder('utf-8', {fatal: true});
 let size = 0;
 let body = '';
 try {
  for (;;) {
   const {done, value} = await reader.read();
   if (done) break;
   size += value.length;
   if (size > 20_000) throw Error('Note too large');
   body += decoder.decode(value, {stream: true});
  }
  return JSON.parse(body + decoder.decode());
 } finally {
  await reader.cancel();
 }
}

export async function onRequest({request, env, params}) {
 const recipe = params.recipe;
 if (typeof recipe !== 'string' || recipe.length >= 150 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(recipe))
  return reply({error: 'Recipe not found.'}, 404);
 if (!env.FAMILY_NOTES) return reply({error: 'Notes are temporarily unavailable.'}, 503);
 if (request.method !== 'GET' && request.method !== 'POST') return reply({}, 405, {Allow: 'GET, POST'});
 if (request.headers.get('X-Family-Note') !== '1') return reply({error: 'Open a recipe to use family notes.'}, 403);

 const url = new URL(request.url);
 const token = editorToken(request);
 const mergedRecipe = Object.hasOwn(mergedNoteRecipes, recipe) ? mergedNoteRecipes[recipe] : recipe;
 try {
  if (request.method === 'GET') {
   if (!token) {
    const issued = hex(crypto.getRandomValues(new Uint8Array(32)));
    return reply({note: null}, 200, editorCookie(issued));
   }
   const note = await env.FAMILY_NOTES.prepare(
    `SELECT ${noteFields} FROM family_notes
     WHERE recipe IN (?, ?) AND editor_digest = ? ORDER BY recipe = ? DESC LIMIT 1`
   ).bind(recipe, mergedRecipe, await editorDigest(token), recipe).first();
   return reply({note});
  }

  if (request.headers.get('Origin') !== url.origin ||
      request.headers.get('Content-Type')?.split(';', 1)[0] !== 'application/json')
   return reply({error: 'Open the recipe to save a note.'}, 403);
  if (!token) return reply({error: 'Allow cookies for this site to save and edit your note.'}, 403);

  const data = await readBody(request).catch(() => null);
  if (typeof data?.context !== 'string' || data.context.length > 4000 ||
      typeof data.contributor !== 'string' || data.contributor.length > 120 ||
      ['writer', 'credit'].some(field => data[field] !== undefined &&
       (typeof data[field] !== 'string' || data[field].length > 120)) ||
      !Number.isSafeInteger(data.revision) || data.revision < 0)
   return reply({error: 'Use up to 120 characters per name and 4,000 characters for your note.'}, 400);

  const contributor = data.contributor.trim();
  const context = data.context.trim();
  const writer = data.writer?.trim() ?? null;
  const credit = data.credit?.trim() ?? null;
  if (!context && !writer && !credit)
   return reply({error: 'Enter an author name or write a note before saving.'}, 400);

  const page = await env.ASSETS.fetch(new URL('/recipes/' + recipe, url));
  if (!page.ok || !(await page.text()).includes('id="revision-form"'))
   return reply({error: 'Recipe not found.'}, 404);

  const digest = await editorDigest(token);
  let storageRecipe = recipe;
  if (data.revision > 0 && mergedRecipe !== recipe) {
   const existing = await env.FAMILY_NOTES.prepare(
    'SELECT recipe FROM family_notes WHERE recipe IN (?, ?) AND editor_digest = ? ORDER BY recipe = ? DESC LIMIT 1'
   ).bind(recipe, mergedRecipe, digest, recipe).first();
   storageRecipe = existing?.recipe || recipe;
  }
  const note = data.revision === 0
   ? await env.FAMILY_NOTES.prepare(
    `INSERT INTO family_notes (id, recipe, editor_digest, contributor, context, writer, credit)
     VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (recipe, editor_digest) DO NOTHING RETURNING ${noteFields}`
   ).bind(crypto.randomUUID(), recipe, digest, contributor, context, writer ?? '', credit ?? '').first()
   : await env.FAMILY_NOTES.prepare(
    `UPDATE family_notes SET contributor = ?, context = ?, writer = COALESCE(?, writer),
     credit = COALESCE(?, credit), revision = revision + 1,
     updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
     WHERE recipe = ? AND editor_digest = ? AND revision = ? RETURNING ${noteFields}`
   ).bind(contributor, context, writer, credit, storageRecipe, digest, data.revision).first();
  if (!note) {
   const previous = await env.FAMILY_NOTES.prepare(
    `SELECT ${noteFields} FROM family_notes WHERE recipe = ? AND editor_digest = ?`
   ).bind(storageRecipe, digest).first();
   if (previous?.contributor === contributor && previous.context === context &&
       (writer === null || writer === previous.writer) && (credit === null || credit === previous.credit))
    return reply({note: previous});
   return reply({error: 'This note has changed. Copy your text, then reload the recipe to edit the saved note.'}, 409);
  }
  return reply({note}, 200, editorCookie(token));
 } catch {
  return reply({error: 'Could not save or load the note. Please try again.'}, 503);
 }
}
