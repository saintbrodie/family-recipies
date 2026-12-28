const modal=document.querySelector('dialog');
const modalImg=modal.querySelector('img');
const modalPrev=document.getElementById('dialog-prev');
const modalNext=document.getElementById('dialog-next');
const modalCount=document.getElementById('dialog-count');
const modalClose=document.getElementById('dialog-close');
const photos=[...document.querySelectorAll('figure img')].map(img=>({src:img.src,alt:img.alt}));
let activePhoto=0;
function showModalPhoto(index){
 if(!photos.length)return;
 activePhoto=(index+photos.length)%photos.length;
 modalImg.src=photos[activePhoto].src;
 modalImg.alt=photos[activePhoto].alt;
 const multi=photos.length>1;
 if(modalPrev)modalPrev.hidden=!multi;
 if(modalNext)modalNext.hidden=!multi;
 if(modalCount)modalCount.textContent=multi?`Card ${activePhoto+1} of ${photos.length}`:'Original card';
 if(!modal.open)modal.showModal();
}
if(modalPrev)modalPrev.onclick=e=>{e.stopPropagation();showModalPhoto(activePhoto-1)};
if(modalNext)modalNext.onclick=e=>{e.stopPropagation();showModalPhoto(activePhoto+1)};
if(modalClose)modalClose.onclick=e=>{e.stopPropagation();modal.close()};
modal.addEventListener('click',e=>{if(e.target===modal||e.target===modalImg)modal.close()});
modal.addEventListener('keydown',e=>{
 if(photos.length>1&&e.key==='ArrowLeft'){e.preventDefault();showModalPhoto(activePhoto-1)}
 if(photos.length>1&&e.key==='ArrowRight'){e.preventDefault();showModalPhoto(activePhoto+1)}
});
for (const peek of document.querySelectorAll('.card-peek[data-index]')) {
 peek.onclick=()=>showModalPhoto(Number(peek.dataset.index)||0);
}
for (const link of document.querySelectorAll('.open-sources')) {
 link.onclick=()=>{const d=document.getElementById('original-sources');if(d)d.open=true};
}
[...document.querySelectorAll('figure')].forEach((fig,idx)=>{
 if(fig.dataset.withheld)return;
 fig.tabIndex=0;
 fig.setAttribute('role','button');
 fig.setAttribute('aria-label','Enlarge photo '+fig.dataset.photo);
 fig.onclick=()=>showModalPhoto(idx);
 fig.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();fig.click()}};
});
function showLines(ids) {
 document.querySelectorAll('.hit').forEach(row=>row.classList.remove('hit'));
 document.querySelectorAll('figure i').forEach(box=>box.remove());
 const lines=ids.map(id=>document.getElementById('line-'+id));
 for(const line of lines){
  line.closest('details').open=true;
  line.classList.add('hit');
  const fig=line.closest('.source').querySelector('figure');
  if(fig.dataset.withheld)continue;
  const [x,y,w,height]=line.dataset.box.split(',').map(Number), edge=Number(fig.dataset.edge);
  const box=document.createElement('i');
  Object.assign(box.style,{left:100*x/edge+'%',top:100*y+'%',width:100*Math.min(w,edge-x)/edge+'%',height:100*height+'%'});
  fig.append(box);
 }
 const figure=lines[0].closest('.source').querySelector('figure');
 const target=matchMedia('(max-width:730px)').matches&&!figure.dataset.withheld?figure:lines[0];
 target.scrollIntoView({block:'center'});
}
for(const b of document.querySelectorAll('[data-refs]'))b.onclick=()=>showLines(b.dataset.refs.split(' '));
for(const line of document.querySelectorAll('[data-box]'))line.onclick=()=>showLines([line.id.slice(5)]);
for(const li of document.querySelectorAll('article .grid ul li')){
 li.setAttribute('role','checkbox');
 li.setAttribute('aria-checked','false');
 li.tabIndex=0;
 const toggle=()=>{
  const next=!li.classList.contains('checked');
  li.classList.toggle('checked',next);
  li.setAttribute('aria-checked',String(next));
 };
 li.addEventListener('click',e=>{if(!e.target.closest('a,button'))toggle()});
 li.addEventListener('keydown',e=>{if((e.key===' '||e.key==='Enter')&&!e.target.closest('a,button')){e.preventDefault();toggle()}});
}
const printBtn=document.getElementById('print-recipe');
if(printBtn)printBtn.onclick=()=>window.print();
const shareBtn=document.getElementById('share-recipe');
if(shareBtn){
 shareBtn.onclick=async()=>{
  const statusEl=document.getElementById('favorite-status');
  try{
   if(navigator.share){
    await navigator.share({title:document.title,url:location.href});
    return;
   }
   await navigator.clipboard.writeText(location.href);
   if(statusEl)statusEl.textContent='Link copied — paste it into a text or email.';
  }catch(e){
   if(e?.name!=='AbortError'&&statusEl)statusEl.textContent='Copy the web address at the top of your browser to share.';
  }
 };
}

const previous=new URLSearchParams(location.search).get('from');
if(previous && document.querySelector('.back')){
 const back=document.querySelector('.back');
 back.href='../Fairmont.html#'+new URLSearchParams(previous).toString();
 back.textContent='← Back to results';
}

const familyButton=document.getElementById('family-favorite');
if(feedback.hosted && familyButton){
 const recipe=familyButton.closest('article').id;
 const familyStatus=document.getElementById('family-favorite-hint');
 const render=state=>{
  const selected=state.selected.includes(recipe);
  const count=state.counts[recipe]||0;
  familyButton.setAttribute('aria-pressed',String(selected));
  familyStatus.textContent=count?`${count} family ${count===1?'vote':'votes'}`:'Mark a recipe your family made often.';
 };
 familyButton.parentElement.hidden=false;
 async function refreshFamily(){
  try{
   render(await feedback.familyFavorites({voter:true}));
   familyButton.disabled=false;
  }catch(error){familyStatus.textContent=error.message}
 }
 familyButton.addEventListener('click',async()=>{
  const selected=familyButton.getAttribute('aria-pressed')!=='true';
  familyButton.disabled=true;
  try{render(await feedback.familyFavorites({vote:{recipe,selected}}))}
  catch(error){familyStatus.textContent=error.message}
  finally{familyButton.disabled=false}
 });
 window.addEventListener('pageshow',event=>{if(event.persisted)refreshFamily()});
 refreshFamily();
}

async function setupFeedback(){
 const favorite=document.getElementById('favorite');
 if(!favorite)return;
 const article=document.querySelector('article');
 const recipe=article.id;
 if(article.dataset.recipeAliases)feedback.setAliases(JSON.parse(article.dataset.recipeAliases));
 else if(article.dataset.legacyId)feedback.setAliases({[article.dataset.legacyId]:recipe});
 const details=document.getElementById('family-feedback');
 const form=document.getElementById('revision-form');
 const status=document.getElementById('feedback-status');
 const favoriteStatus=document.getElementById('favorite-status');
 const locationLabel=document.getElementById('note-location');
 const received=document.getElementById('received-notes');
 const fieldset=form.querySelector('fieldset');
 const authorFields=document.getElementById('author-fields');
 const saveButton=document.getElementById('save-feedback');
 let personal=feedback.empty();
 let revision=0;
 let requestedFocus;

 function drawFavorite(){
  const selected=personal.favorites.includes(recipe);
  favorite.setAttribute('aria-pressed',String(selected));
  const label=favorite.querySelector('span');
  if(label)label.textContent=selected?'Favorited':'Favorite';
  else favorite.textContent=selected?'Favorited':'Favorite';
 }
 function reveal(forAuthor){
  details.open=true;
  if(forAuthor)authorFields.open=true;
 }
 function openNote(){
  if(location.hash==='#author-fields')reveal(true);
  if(location.hash==='#family-feedback')reveal(false);
 }
 function focusRequestedField(){
  if(!requestedFocus||fieldset.disabled)return;
  requestedFocus.focus({preventScroll:true});
  requestedFocus.scrollIntoView({block:'center'});
  requestedFocus=null;
 }
 for(const [id,forAuthor] of [['open-feedback',false],['open-author',true]]){
  document.getElementById(id).addEventListener('click',event=>{
   event.preventDefault();
   reveal(forAuthor);
   requestedFocus=form.elements[forAuthor?'writer':'context'];
   (forAuthor?authorFields:details).scrollIntoView({block:'start'});
   focusRequestedField();
  });
 }
 window.addEventListener('hashchange',openNote);
 openNote();
 locationLabel.textContent=feedback.hosted?
  'Your note and suggested names go privately to the archive keeper. You can edit them here from the same browser.':
  feedback.local?'Your changes are saved in the private archive.':'Your changes are saved in this browser.';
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
  form.elements.context.value=note.context;
  form.elements.writer.value=note.writer||'';
  form.elements.credit.value=note.credit||'';
  if(note.writer||note.credit)authorFields.open=true;
 }
 function suggestNames(){
  return ['writer','credit'].some(field=>form.elements[field].value.trim());
 }
 function updateSaveLabel(){
  saveButton.textContent=suggestNames()?'Save author suggestion':'Save note';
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
  const writer=form.elements.writer.value.trim();
  const credit=form.elements.credit.value.trim();
  if(!context&&!writer&&!credit){
   status.textContent='Enter an author name or write a note before saving.';
   return;
  }
  fieldset.disabled=true;
  status.textContent='Saving…';
  try{
   if(feedback.hosted){
    const saved=await feedback.hostedNote(recipe,{contributor,context,writer,credit,revision});
    revision=saved.revision;
    status.className='by status-saved';
    status.textContent=writer||credit?'Author suggestion saved for the archive keeper.':'Note saved for the archive keeper.';
   }else{
    const note={id:personal.notes[recipe]?.id||crypto.randomUUID(),recipe,contributor,
     context,writer,credit};
    personal=await feedback.update({type:'note',note});
    status.className='by status-saved';
    const savedLabel=writer||credit?'Author suggestion':'Note';
    status.textContent=feedback.local?savedLabel+' saved in the private archive.':savedLabel+' saved in this browser.';
   }
  }catch(error){status.className='by';status.textContent=error.message||'Could not save the note.'}
  finally{fieldset.disabled=false}
 }
 form.addEventListener('submit',event=>{event.preventDefault();saveNote()});
 form.addEventListener('input',updateSaveLabel);
 updateSaveLabel();
 fieldset.disabled=false;
 focusRequestedField();
}

setupFeedback();
