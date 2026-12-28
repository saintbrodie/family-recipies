'use strict';

async function setupFeatured() {
 const {rows,other,aliases}=JSON.parse(document.getElementById('data').textContent);
 const hash=location.hash.slice(1);
 const params=new URLSearchParams(hash);
 const key=params.get('edit-featured');
 const filters=['q','person','category','format','sort','favorites','family','help','page'];
 if(key===null&&(filters.some(filter=>params.has(filter))||Object.hasOwn(aliases,hash)||
  other.includes(hash)||rows.some(row=>row.id===hash))){
  location.replace('Fairmont.html'+location.hash);
  return;
 }
 if(!feedback.hosted)return;
 const section=document.getElementById('featured');
 const cards=document.getElementById('featured-recipes');
 const status=document.getElementById('featured-status');
 const edit=document.getElementById('edit-featured');
 const dialog=document.getElementById('featured-editor');
 const search=document.getElementById('featured-search');
 const options=document.getElementById('featured-options');
 const selection=document.getElementById('featured-selection');
 const save=document.getElementById('save-featured');
 const editorStatus=document.getElementById('featured-editor-status');
 const byId=new Map(rows.map(row=>[row.id,row]));
 let state;
 let chosen=new Set();
 let ranked=rows;

 async function request(options={}){
  const response=await fetch('/api/featured',{cache:'no-store',...options});
  const body=await response.json().catch(()=>({}));
  if(!response.ok||!Array.isArray(body.recipes))throw Error(body.error||'Featured recipes are unavailable.');
  return body;
 }

 function display(){
  const featured=state.recipes.map(id=>byId.get(id)).filter(Boolean);
  cards.replaceChildren(...featured.map(row=>recipeCard(row,{heading:'h3'})));
  status.textContent=featured.length?'':'Family picks will appear here.';
  edit.hidden=!state.canEdit;
  section.hidden=false;
 }

 function showCount(){
  selection.textContent=`${chosen.size} selected`;
  save.disabled=JSON.stringify([...chosen])===JSON.stringify(state.recipes);
 }

 function renderChoices(){
  const term=search.value.trim().toLocaleLowerCase();
  const entries=ranked.filter(row=>row.title.toLocaleLowerCase().includes(term));
  const labels=entries.map(row=>{
   const label=document.createElement('label');
   const checkbox=document.createElement('input');
   checkbox.type='checkbox';
   checkbox.value=row.id;
   checkbox.checked=chosen.has(row.id);
   checkbox.onchange=()=>{
    if(checkbox.checked)chosen.add(row.id);
    else chosen.delete(row.id);
    showCount();
   };
   const name=document.createElement('span');
   name.textContent=row.title;
   label.append(checkbox,name);
   if(row.votes){
    const count=document.createElement('span');
    count.className='by';
    count.textContent=`${row.votes} ${row.votes===1?'favorite':'favorites'}`;
    label.append(count);
   }
   return label;
  });
  options.replaceChildren(...labels);
  if(!labels.length)options.textContent='No matching recipes.';
 }

 async function openEditor(){
  edit.disabled=true;
  try{
   const [current,favorites]=await Promise.all([request(),feedback.favorites().catch(()=>({counts:{}}))]);
   state=current;
   display();
   if(!state.canEdit)throw Error('Open the private editor shortcut again.');
   chosen=new Set(state.recipes.filter(id=>byId.has(id)));
   ranked=rows.map(row=>({...row,votes:favorites.counts[row.id]||0})).sort((a,b)=>
    Number(chosen.has(b.id))-Number(chosen.has(a.id))||b.votes-a.votes||a.title.localeCompare(b.title));
   search.value='';
   editorStatus.textContent='';
   renderChoices();
   showCount();
   dialog.showModal();
   search.focus();
  }catch(error){status.textContent=error.message}
  finally{edit.disabled=false}
 }

 edit.onclick=openEditor;
 search.oninput=renderChoices;
 document.getElementById('close-featured').onclick=()=>dialog.close();
 document.getElementById('featured-form').onsubmit=async event=>{
  event.preventDefault();
  if(save.disabled)return;
  save.disabled=true;
  const fields=dialog.querySelectorAll('input,button');
  fields.forEach(field=>field.disabled=true);
  try{
   state=await request({method:'PUT',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({recipes:[...chosen],revision:state.revision})});
   display();
   dialog.close();
  }catch(error){editorStatus.textContent=error.message}
  finally{fields.forEach(field=>field.disabled=false);showCount()}
 };

 if(key!==null)history.replaceState(null,'','#featured');
 try{
  state=await request(key===null?{}:{method:'POST',headers:{Authorization:'Bearer '+key}});
  display();
  if(key!==null)await openEditor();
 }catch(error){
  section.hidden=false;
  status.textContent=error.message;
 }
}

setupFeatured();
