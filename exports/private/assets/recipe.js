const modal=document.querySelector('dialog');
modal.addEventListener('click',()=>modal.close());
for (const peek of document.querySelectorAll('.card-peek')) {
 peek.onclick=()=>{modal.querySelector('img').src=peek.dataset.src;modal.showModal()};
}
for (const link of document.querySelectorAll('.open-sources')) {
 link.onclick=()=>{const d=document.getElementById('original-sources');if(d)d.open=true};
}
for (const fig of document.querySelectorAll('figure')) {
 const img=fig.querySelector('img');

 fig.tabIndex=0;
 fig.setAttribute('role','button');
 fig.setAttribute('aria-label','Enlarge photo '+fig.dataset.photo);
 fig.onclick=()=>{modal.querySelector('img').src=img.src;modal.showModal()};
 fig.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();fig.click()}};
}
function showLines(ids) {
 document.querySelectorAll('.hit').forEach(row=>row.classList.remove('hit'));
 document.querySelectorAll('figure i').forEach(box=>box.remove());
 const lines=ids.map(id=>document.getElementById('line-'+id));
 for(const line of lines){
  line.closest('details').open=true;
  line.classList.add('hit');
  const fig=line.closest('.source').querySelector('figure');
  const [x,y,w,height]=line.dataset.box.split(',').map(Number), edge=Number(fig.dataset.edge);
  const box=document.createElement('i');
  Object.assign(box.style,{left:100*x/edge+'%',top:100*y+'%',width:100*Math.min(w,edge-x)/edge+'%',height:100*height+'%'});
  fig.append(box);
 }
 const target=matchMedia('(max-width:730px)').matches?lines[0].closest('.source').querySelector('figure'):lines[0];
 target.scrollIntoView({block:'center'});
}
for(const b of document.querySelectorAll('[data-refs]'))b.onclick=()=>showLines(b.dataset.refs.split(' '));
for(const line of document.querySelectorAll('[data-box]'))line.onclick=()=>showLines([line.id.slice(5)]);
for(const li of document.querySelectorAll('article .grid ul li')){
 li.addEventListener('click',e=>{if(!e.target.closest('a,button'))li.classList.toggle('checked')});
}
const printBtn=document.getElementById('print-recipe');
if(printBtn)printBtn.onclick=()=>window.print();

const previous=new URLSearchParams(location.search).get('from');
if(previous && document.querySelector('.back')){
 const back=document.querySelector('.back');
 back.href='../Fairmont.html#'+new URLSearchParams(previous).toString();
 back.textContent='← Back to results';
}

async function setupFeedback(){
 const favorite=document.getElementById('favorite');
 if(!favorite)return;
 const recipe=document.querySelector('article').id;
 const details=document.getElementById('family-feedback');
 const form=document.getElementById('revision-form');
 const status=document.getElementById('feedback-status');
 const favoriteStatus=document.getElementById('favorite-status');
 const locationLabel=document.getElementById('note-location');
 const received=document.getElementById('received-notes');
 const fieldset=form.querySelector('fieldset');
 let personal=feedback.empty();
 let revision=0;

 function drawFavorite(){
  const selected=personal.favorites.includes(recipe);
  favorite.setAttribute('aria-pressed',String(selected));
  favorite.textContent=selected?'★ Favorited':'☆ Favorite';
 }
 function openNote(){
  if(window.location.hash==='#family-feedback')details.open=true;
 }
 document.getElementById('open-feedback').addEventListener('click',()=>{details.open=true});
 window.addEventListener('hashchange',openNote);
 openNote();
 locationLabel.textContent=feedback.hosted?
  'Saved privately for the family archive keeper (not shown to other visitors). You can edit your note here in this same browser.':
  feedback.local?'Your note is saved in the private archive.':'Your note is saved in this browser.';
 try{
  personal=await feedback.load();
  drawFavorite();
  favorite.disabled=false;
  for(const note of personal.received.filter(n=>n.recipe===recipe)){
   const entry=document.createElement('div');
   entry.className='received-note';
   const text=[note.contributor||'Family note',
    note.writer&&'Card writer suggested: '+note.writer,
    note.credit&&'Recipe contributor suggested: '+note.credit,note.context];
   entry.textContent=text.filter(Boolean).join('\n');
   received.append(entry);
  }
 }catch{
  favoriteStatus.textContent='Saved favorites are unavailable.';
 }
 favorite.addEventListener('click',async()=>{
  favorite.disabled=true;
  try{
   personal=await feedback.update({type:'favorite',recipe,selected:!personal.favorites.includes(recipe)});
   drawFavorite();
   favoriteStatus.textContent=personal.favorites.includes(recipe)?'Added to Favorites.':'Removed from Favorites.';
  }catch{favoriteStatus.textContent='Could not save your favorite.'}
  finally{favorite.disabled=false}
 });
 function fillNote(note){
  form.elements.contributor.value=note.contributor;
  form.elements.context.value=[note.writer&&'Card writer: '+note.writer,
   note.credit&&'Recipe contributor: '+note.credit,note.context].filter(Boolean).join('\n');
 }
 if(feedback.hosted){
  try{
   const saved=await feedback.hostedNote(recipe);
   if(saved){
    fillNote(saved);
    revision=saved.revision;
   }else if(personal.notes[recipe]){
    fillNote(personal.notes[recipe]);
    status.textContent='Your earlier draft is here. Select Save note to send it.';
   }
  }catch(error){
   status.textContent=error.message+' Reload the recipe to try again.';
   return;
  }
 }else if(personal.notes[recipe]){
  fillNote(personal.notes[recipe]);
 }
 async function saveNote(){
  const contributor=form.elements.contributor.value.trim();
  const context=form.elements.context.value.trim();
  if(!context){
   status.textContent='Write a note before saving.';
   return;
  }
  fieldset.disabled=true;
  status.textContent='Saving…';
  try{
   if(feedback.hosted){
    const saved=await feedback.hostedNote(recipe,{contributor,context,revision});
    revision=saved.revision;
    status.textContent='Note saved. You can edit it here anytime.';
   }else{
    const note={id:personal.notes[recipe]?.id||crypto.randomUUID(),recipe,contributor,
     context,writer:'',credit:''};
    personal=await feedback.update({type:'note',note});
    status.textContent=feedback.local?'Note saved in the private archive.':'Note saved in this browser.';
   }
  }catch(error){status.textContent=error.message||'Could not save the note.'}
  finally{fieldset.disabled=false}
 }
 form.addEventListener('submit',event=>{event.preventDefault();saveNote()});
 fieldset.disabled=false;
}

setupFeedback();
