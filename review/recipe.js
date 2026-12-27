const modal=document.querySelector('dialog');
modal.addEventListener('click',()=>modal.close());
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
 let personal=feedback.empty();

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
 locationLabel.textContent=feedback.local?
  'Saved in your private archive. Download a copy if you want to share it.':
  'Saved in this browser. Download and send the file to share it with the family archive.';
 try{
  personal=await feedback.load();
  drawFavorite();
  favorite.disabled=false;
  const note=personal.notes[recipe];
  for(const field of Object.keys(feedback.fields)){
   if(note&&form.elements[field])form.elements[field].value=note[field];
  }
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
 function formNote(){
  const note={id:personal.notes[recipe]?.id||crypto.randomUUID(),recipe};
  for(const field of Object.keys(feedback.fields))note[field]=(form.elements[field]?.value||'').trim();
  if(!feedback.validNote(note))throw Error('Add a writer, recipe contributor, or note.');
  return note;
 }
 async function saveNote(share){
  for(const button of form.querySelectorAll('button'))button.disabled=true;
  let note;
  try{
   note=formNote();
   personal=await feedback.update({type:'note',note});
   if(share){
    feedback.download([note],recipe+'-revision-note');
    status.textContent='Note downloaded. Send the file to share it.';
    return;
   }
   status.textContent=feedback.local?'Saved in the private archive.':'Saved in this browser.';
  }catch(error){status.textContent=error.message||'Could not save the note.'}
  finally{for(const button of form.querySelectorAll('button'))button.disabled=false}
 }
 form.addEventListener('submit',event=>{event.preventDefault();saveNote(false)});
 document.getElementById('share-note').addEventListener('click',()=>saveNote(true));
 for(const button of form.querySelectorAll('button'))button.disabled=false;
}

setupFeedback();
