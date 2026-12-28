'use strict';
const $=id=>document.getElementById(id);
const {rows,other,aliases={}}=JSON.parse($('data').textContent);
feedback.setAliases(aliases);
const fields=['q','person','category','format','sort'];
const size=12;
const norm=text=>text.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f’']/g,'').replace(/[^a-z0-9]+/g,' ').trim();
const matches=rows.map(d=>({...d,search:norm(d.text)}));
const categoryCounts=new Map();
for(const d of rows)categoryCounts.set(d.category,(categoryCounts.get(d.category)||0)+1);
const pillContainer=$('category-pills');
if(pillContainer){
 const ordered=[...categoryCounts.entries()].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]));
 const items=[['',`All (${rows.length})`],...ordered.map(([c,n])=>[c,`${c} (${n})`])];
 for(const [val,label] of items){
  const btn=document.createElement('button');
  btn.type='button';
  btn.className='pill';
  btn.dataset.category=val;
  btn.textContent=label;
  btn.setAttribute('aria-pressed','false');
  btn.addEventListener('click',()=>{$('category').value=val;update()});
  pillContainer.append(btn);
 }
}
if(!feedback.hosted)$('revision-notes').hidden=false;
let personal=feedback.empty();
const familyButton=$('family-favorites');
let familyCounts={}, familyStatus='';
familyButton.hidden=!feedback.hosted;
const titles=new Map(rows.map(row=>[row.id,row.title]));
function element(tag,cls,text){
 const e=document.createElement(tag);
 if(cls)e.className=cls;
 if(text)e.textContent=text;
 return e;
}
function readFilters(){
 const filter=new URLSearchParams();
 for(const name of fields)if($(name).value)filter.set(name,$(name).value);
 if($('favorites').getAttribute('aria-pressed')==='true')filter.set('favorites','1');
 if(!familyButton.hidden && familyButton.getAttribute('aria-pressed')==='true')filter.set('family','1');
 if($('needs-help')?.getAttribute('aria-pressed')==='true')filter.set('help','1');
 return filter;
}
function show(){
 const hash=location.hash.slice(1);
 if(Object.hasOwn(aliases,hash)){
  location.replace('recipes/'+aliases[hash]+'.html');
  return;
 }
 if(rows.some(d=>d.id===hash)||other.includes(hash)){
  location.replace('recipes/'+hash+'.html');
  return;
 }
 const state=new URLSearchParams(hash);
 for(const key of fields)$(key).value=state.get(key)||'';
 const activeCat=$('category').value;
 if(pillContainer){
  for(const btn of pillContainer.querySelectorAll('.pill'))
   btn.setAttribute('aria-pressed',String(btn.dataset.category===activeCat));
 }
 const onlyFavorites=state.get('favorites')==='1';
 const onlyFamily=feedback.hosted && state.get('family')==='1';
 familyButton.setAttribute('aria-pressed',String(onlyFamily));
 const onlyHelp=state.get('help')==='1';
 $('favorites').setAttribute('aria-pressed',String(onlyFavorites));
 if($('needs-help'))$('needs-help').setAttribute('aria-pressed',String(onlyHelp));
 const favorites=new Set(personal.favorites);
 const helpTotal=matches.filter(d=>d.needs_help).length;
 $('favorites').textContent=favorites.size?`Favorites (${favorites.size})`:'Favorites';
 if($('needs-help'))$('needs-help').textContent=helpTotal?`Needs help (${helpTotal})`:'Needs help';
 const filter=readFilters(), person=$('person').value, category=$('category').value, format=$('format').value, sort=$('sort').value;
 const terms=norm($('q').value).split(' ').filter(Boolean);
 const result=matches.filter(d=>
  (!onlyFavorites||favorites.has(d.id))&&(!onlyFamily||familyCounts[d.id]>0)&&
  (!onlyHelp||d.needs_help)&&(!category||category===d.category)&&(!format||format===d.format)&&
  (!person||(person==='unknown'?!d.people.length:d.people.includes(person)))&&terms.every(t=>d.search.includes(t)));
 result.sort((a,b)=>(onlyFamily&&(familyCounts[b.id]-familyCounts[a.id]))||
  (sort==='category'&&a.category.localeCompare(b.category))||(sort==='desc'?-1:1)*a.title.localeCompare(b.title));
 const pages=Math.max(1,Math.ceil(result.length/size));
 const page=Math.min(pages,Math.max(1,parseInt(state.get('page'),10)||1));
 const start=(page-1)*size;
 if(page>1)filter.set('page',String(page));
 $('clear').hidden=!onlyFavorites&&!onlyFamily&&!onlyHelp&&!fields.some(k=>k!=='sort'&&$(k).value);
 $('count').textContent=(pages>1?(start+1)+'–'+Math.min(start+size,result.length)+' of ':'')+result.length+(result.length===1?' recipe':' recipes');
 $('results').replaceChildren();
 if(!result.length){
  const empty=element('section','empty');
  empty.append(element('h2','',onlyFamily?'Family Favorites':'No recipes found'),element('p','',
   onlyFamily&&familyStatus?familyStatus:onlyFamily&&!Object.keys(familyCounts).length?
   'Open a recipe and select Family favorite to start the list.':onlyFavorites&&!favorites.size?
   'Open a recipe and select Favorite to add it here.':'Try another ingredient or clear your filters.'));
  $('results').append(empty);
 }
 for(const d of result.slice(start,start+size)){
  const card=element('a','card');
  card.href='recipes/'+d.id+'.html'+(filter.size?'?from='+encodeURIComponent(filter.toString()):'');
  const img=element('img');
  img.src='assets/thumb-'+d.id+'.jpg';img.alt='';img.loading='lazy';
  const copy=element('div','copy');
  copy.append(element('small','',d.category),element('h2','',d.title),element('span','caption',d.caption));
  if(favorites.has(d.id))copy.append(element('span','saved-star','★ Favorite'));
  if(onlyFamily)copy.append(element('span','saved-star',`${familyCounts[d.id]} family ${familyCounts[d.id]===1?'vote':'votes'}`));
  if(d.needs_help)copy.append(element('span','needs-help-badge','Needs reading help'));
  card.append(img,copy);$('results').append(card);
 }
 $('pager').replaceChildren();
 function pageLink(n,label){
  const params=readFilters();
  if(n>1)params.set('page',String(n));
  const a=element('a','',label);
  a.href='#'+params.toString();
  if(n===page)a.setAttribute('aria-current','page');
  a.addEventListener('click',()=>window.scrollTo(0,0));
  $('pager').append(a);
 }
 if(pages>1){
  if(page>1)pageLink(page-1,'← Previous');
  const shown=new Set([1,pages]);
  for(let n=Math.max(1,page-1);n<=Math.min(pages,page+1);n++)shown.add(n);
  let prev=0;
  for(const n of [...shown].sort((a,b)=>a-b)){
   if(prev&&n-prev>1)$('pager').append(element('span','by','…'));
   pageLink(n,String(n));
   prev=n;
  }
  if(page<pages)pageLink(page+1,'Next →');
 }
}
function update(){
 const hash=readFilters().toString();
 history.replaceState(null,'','#'+hash);
 show();
}
for(const key of fields)$(key).addEventListener(key==='q'?'input':'change',update);
$('clear').onclick=()=>{
 for(const name of fields)$(name).value='';
 $('favorites').setAttribute('aria-pressed','false');
 familyButton.setAttribute('aria-pressed','false');
 if($('needs-help'))$('needs-help').setAttribute('aria-pressed','false');
 update();$('q').focus();
};
$('favorites').onclick=()=>{
 $('favorites').setAttribute('aria-pressed',String($('favorites').getAttribute('aria-pressed')!=='true'));
 familyButton.setAttribute('aria-pressed','false');
 update();
};
familyButton.onclick=()=>{
 familyButton.setAttribute('aria-pressed',String(familyButton.getAttribute('aria-pressed')!=='true'));
 $('favorites').setAttribute('aria-pressed','false');
 update();
 refreshFamilyFavorites();
};
if($('needs-help'))$('needs-help').onclick=()=>{
 $('needs-help').setAttribute('aria-pressed',String($('needs-help').getAttribute('aria-pressed')!=='true'));
 update();
};

function allNotes(){
 return [...Object.values(personal.notes),...personal.received];
}
function updateNotes(){
 const notes=allNotes().sort((a,b)=>(titles.get(a.recipe)||a.recipe).localeCompare(titles.get(b.recipe)||b.recipe));
 $('notes-list').replaceChildren(...notes.map(note=>{
  const item=element('li');
  if(titles.has(note.recipe)){
   const link=element('a','',titles.get(note.recipe));
   link.href='recipes/'+note.recipe+'.html#family-feedback';
   item.append(link);
  }else{
   item.append(element('span','',note.recipe));
  }
  if(note.contributor)item.append(element('span','by',' · '+note.contributor));
  return item;
 }));
 $('download-notes').disabled=!notes.length&&!personal.favorites.length;
}
$('download-notes').onclick=()=>feedback.download(allNotes(),'fairmont-feedback',personal.favorites);
$('import-notes').onclick=()=>$('note-files').click();
$('note-files').onchange=async()=>{
 const files=[...$('note-files').files];
 $('note-files').value='';
 if(!files.length)return;
 try{
  if(files.reduce((sum,file)=>sum+file.size,0)>1_000_000)throw Error('Import up to 1 MB of notes at a time.');
  const packages=await Promise.all(files.map(async file=>feedback.readFile(await file.text())));
  const before=personal.received.length;
  const priorFavorites=personal.favorites.length;
  personal=await feedback.update({type:'import',notes:packages.flatMap(file=>file.notes),
   favorites:packages.flatMap(file=>file.favorites).filter(id=>titles.has(id))});
  const added=personal.received.length-before;
  const saved=personal.favorites.length-priorFavorites;
  show();
  updateNotes();
  $('notes-status').textContent=added||saved?`${added} notes and ${saved} favorites imported.`:'Nothing new to import.';
 }catch(error){$('notes-status').textContent=error.message}
};
async function refresh(){
 try{personal=await feedback.load()}
 catch{$('notes-status').textContent='Saved favorites and notes are unavailable in this browser.'}
 show();
 updateNotes();
}
async function refreshFamilyFavorites(){
 if(!feedback.hosted)return;
 familyStatus='Loading family favorites…';
 show();
 try{
  familyCounts=(await feedback.familyFavorites()).counts;
  familyStatus='';
 }catch(error){familyStatus=error.message}
 show();
}
window.addEventListener('hashchange',show);
window.addEventListener('pageshow',event=>{if(event.persisted){refresh();refreshFamilyFavorites()}});
window.addEventListener('storage',refresh);
refresh();
refreshFamilyFavorites();
