'use strict'
const $=id=>document.getElementById(id), el=(tag,text,cls)=>{let a=document.createElement(tag);if(text!=null)a.textContent=text;if(cls)a.className=cls;return a}
let pages,token,page,selected,filter=false,view='source',drawing=false,start=null,dirty=false,inflight=false,failed=false,timer,ready=false
let triage=null,quickMode=false,showPriority=false
const photo=$('photo'), frame=$('frame'), box=$('box'), lines=$('lines')
const critical=s=>s.kind==='ingredient'||/[\d¼½¾⅛⅜⅝⅞⅓⅔°]|\b(cups?|tablespoons?|teaspoons?|minutes?|hours?|overnight|degrees?|ounce[s]?|pounds?|boil|bake|until|simmer|heat|tsp|tbsp)\b/i.test(s.text)
const pending=s=>s.flagged||!s.text.trim()||(critical(s)&&!s.checked)
const waiting=p=>p.segments.filter(pending)
const entry=p=>triage?.entries[p.id]
const quickDone=p=>p.approved||p.quick_review===triage?.version
const quickLines=p=>new Set(entry(p)?.checks.map(check=>check.line))
const quickWaiting=p=>{
 const ids=quickLines(p)
 return p.segments.filter(s=>ids.has(s.id)&&(!s.checked||s.flagged||!s.text.trim()))
}
const quickPages=()=>triage.starter.map(id=>pages.find(p=>p.id===id)).filter(Boolean)
const activePages=()=>quickMode?quickPages():pages
function status(text,error=false){$('save').textContent=text;$('save').className=error?'error':''}
function change(approval=false,finishQuick=false){
 if(!approval)page.approved=false
 if(!finishQuick)delete page.quick_review
 dirty=true;clearTimeout(timer);status('Saving…');summary()
 timer=setTimeout(persist,330)
}
async function persist(){
 clearTimeout(timer)
 if(inflight){await inflight;if(failed)return false}
 if(!dirty)return true
 const target=page, body=JSON.stringify(target)
 dirty=false;failed=false
 inflight=(async()=>{
  try{
   const res=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json','X-Review-Token':token},body})
   const result=await res.json();if(!res.ok)throw Error(result.error||'Save failed')
   target.revision=result.revision;status(dirty?'Saving…':'Saved locally')
  }catch(err){failed=true;dirty=true;status('Unsaved · '+err.message,true)}
 })()
 await inflight;inflight=false
 if(failed)return false
 return dirty?persist():true
}
window.addEventListener('beforeunload',e=>{if(dirty||inflight){e.preventDefault();e.returnValue=''}})
window.addEventListener('pagehide',()=>{if(dirty&&!inflight)persist()})
function summary(){
 let n=pages.filter(p=>p.approved).length, count=waiting(page).length
 $('progress').textContent=n+' of '+pages.length+' reviewed';document.querySelector('progress').max=pages.length;document.querySelector('progress').value=n
 $('checks').textContent='To check ('+count+')'
 $('pending').textContent=page.approved?'Page approved':count?count+' to check':'Ready for review'
 $('hint2').textContent=page.approved?'Editing reopens this page':count?'Check each amount against the image':'Check the complete transcription'
 $('notes').textContent=page.comment||page.ai_review?'Notes •':'Notes'
 $('approve').textContent=page.approved?'Approved ✓':count?'Next check →':'Approve page'
 $('approve').disabled=page.approved
 $('approve').hidden=quickMode
 $('priority').hidden=!quickMode
 $('finish-quick').hidden=!quickMode
 if(quickMode){
  const left=quickWaiting(page).length
  $('pending').textContent=quickDone(page)?'Quick check recorded':left?left+' focused '+(left===1?'line':'lines'):'Photo check'
  $('hint2').textContent='Review the items shown here.'
  $('finish-quick').textContent=quickDone(page)?'Next photo →':left?'Next quick check →':'Finish quick check'
  $('finish-quick').disabled=quickDone(page)&&quickPages().indexOf(page)===quickPages().length-1
 }
}
function showBox(b){
 const [x,y,w,h]=b
 Object.assign(box.style,{left:x*100+'%',top:y*100+'%',width:w*100+'%',height:h*100+'%'})
}
function display(){
 if(!ready||!selected)return
 const stage=frame.parentElement,r=Math.min(stage.clientWidth/photo.naturalWidth,stage.clientHeight/photo.naturalHeight)
 frame.style.width=photo.naturalWidth*r+'px';frame.style.height=photo.naturalHeight*r+'px'
 const [x,y,w,h]=selected.box;showBox(selected.box)
 const c=$('crop'),W=photo.naturalWidth,H=photo.naturalHeight
 let l=Math.max(0,x-.012),t=Math.max(0,y-.012)
 c.width=Math.round(W*(Math.min(1,x+w+.012)-l));c.height=Math.round(H*(Math.min(1,y+h+.012)-t))
 c.getContext('2d').drawImage(photo,l*W,t*H,c.width,c.height,0,0,c.width,c.height)
 $('detail').textContent=(view==='source'?'Source':'Restored')+' detail   /   '+selected.kind+' '+(page.segments.indexOf(selected)+1)
}
new ResizeObserver(display).observe(frame.parentElement)
function closeDetail(){ $('focus').textContent='Detail';document.querySelector('.photo').classList.remove('detail') }
$('focus').onclick=()=>{if(document.querySelector('.photo').classList.toggle('detail'))$('focus').textContent='Full card';else closeDetail();display()}
function loadImage(v){
 ready=false;view=v
 $('source').classList.toggle('on',v==='source');$('clean').classList.toggle('on',v==='clean')
 photo.onload=()=>{ready=true;display()}
 photo.onerror=()=>status('Photo unavailable',true)
 photo.src='/'+v+'/'+page.id+'.jpg'
}
function choose(s,scroll=false){
 if($('save').textContent==='Check highlighted line')status(page.revision?'Saved locally':'Local archive')
 selected=s
 for(const r of lines.children)r.classList.toggle('active',r.dataset.id===s.id)
 const item=lines.querySelector('.active')
 if(item&&scroll)item.scrollIntoView({block:'nearest'})
 display()
}
function size(a){a.style.height='auto';a.style.height=(a.scrollHeight+3)+'px'}
function render(){
 lines.replaceChildren()
 $('priority').classList.toggle('active',showPriority)
 $('checks').classList.toggle('active',!showPriority&&filter);$('all').classList.toggle('active',!showPriority&&!filter)
 const targets=quickLines(page)
 let visible=page.segments.filter(s=>showPriority?targets.has(s.id):!filter||pending(s))
 if(!visible.length)lines.append(el('p',showPriority?'Check the photo for the issue above. Use All lines if you need the full reading.':'All checks complete. Review all lines before approving.','empty'))
 if(!visible.includes(selected)&&visible.length)selected=visible[0]
 for(const s of visible){
  let row=el('div',null,'row'), top=el('div',null,'rowtop'), text=el('textarea'),type=el('select')
  row.dataset.id=s.id;row.append(top,text);lines.append(row)
  const num=page.segments.indexOf(s)+1
  for(let k of ['title','ingredient','instruction','note'])type.append(new Option(k,k))
  type.value=s.kind;type.setAttribute('aria-label','Type of line '+num)
  const verify=el('button'),flag=el('button'),remove=el('button','×','remove')
  remove.title='Remove line';remove.setAttribute('aria-label','Remove line '+num)
  top.append(el('span',String(num).padStart(2,'0'),'index'),type,el('span',null,'grow'),flag,verify,remove)
  function labels(){
   flag.textContent=s.flagged?'⚑ Unsure':'Flag';flag.className=s.flagged?'flag':''
   flag.title=s.flagged?'Clear uncertainty':'Mark uncertain'
   verify.textContent=s.checked?'✓ Checked':critical(s)?'Verify source':'Confirm'
   verify.className=s.checked?'ok':'verify'
   verify.title='Confirm this reading against the source photo'
  }
  labels()
  const issue=entry(page)?.checks.find(check=>check.line===s.id)
  if(showPriority&&issue){
   const evidence=el('div',null,'compare')
   evidence.append(el('span',issue.reason,'compare-label'))
   if(issue.alternate){
    const comparison=el('p',issue.alternate)
    comparison.prepend(el('b','Qwen4 reading · '))
    evidence.append(comparison)
   }
   row.append(evidence)
  }
  text.value=s.text;text.spellcheck=false;text.rows=1;text.setAttribute('aria-label','Transcription line '+num);size(text)
  row.onpointerdown=e=>{if(e.target!==verify)choose(s)};text.onfocus=()=>choose(s)
  text.oninput=()=>{s.text=text.value;s.checked=false;size(text);labels();change()}
  type.onchange=()=>{s.kind=type.value;s.checked=false;labels();change();display()}
  flag.onclick=()=>{s.flagged=!s.flagged;s.checked=false;labels();change()}
  remove.onclick=()=>{
   if(page.segments.length===1||!confirm('Remove this line from the draft? The original reading stays in the archive.'))return
   page.segments.splice(num-1,1);selected=page.segments[Math.min(num-1,page.segments.length-1)];change();render()
  }
  verify.onclick=()=>{
   const prior=selected;choose(s)
   if(prior!==s&&!s.checked){status('Check highlighted line');return}
   if(!s.checked){
    if(!ready||view!=='source'){loadImage('source');status('Check the source, then confirm');return}
    if(!s.text.trim()){text.focus();return}
    if(s.flagged&&!showPriority&&!confirm('Does this reading match the source, including any missing or illegible text you marked?'))return
    s.flagged=false
   }
   s.checked=!s.checked;labels();change()
   if(filter){selected=waiting(page)[0]||s;render();choose(selected,true);if(!waiting(page).length){filter=false;render();lines.scrollTop=0}}
  }
 }
 choose(selected);summary()
}
async function navigate(index){
 if(index<0||index>=pages.length||!(await persist()))return
 closeDetail();page=pages[index];filter=false;showPriority=quickMode
 selected=(showPriority&&quickWaiting(page)[0])||page.segments[0];toggleDraw(false)
 $('name').value=page.title;$('kind').textContent=quickMode?'Quick review':(({print:'Printed recipe',sheet:'Handwritten sheet',card:'Handwritten card',cover:'Booklet cover'})[page.kind]||'Recipe photograph')
 let info=entry(page)
 $('hint').textContent=quickMode?(info.spot_check?'Spot check. Compare the selected amount and scan the card for anything the readers missed.':
  (info.reasons.length?info.reasons.join(' '):'Compare the conflicting readings with the photo.')):(/crossed-out/i.test(page.hint)?'':page.hint);$('imgid').textContent='IMG_'+page.id+'.JPG'
 const current=activePages(), pos=current.indexOf(page)
 $('counter').textContent=(pos+1)+' / '+current.length
 $('prev').disabled=pos===0;$('next').disabled=pos===current.length-1
 history.replaceState(null,'',(quickMode?'?quick=1':'/')+'#'+page.id)
 loadImage('source');render();lines.scrollTop=0
}
$('name').oninput=e=>{page.title=e.target.value;change()}
function step(delta){
 const current=activePages()
 const target=current[current.indexOf(page)+delta]
 if(target)return navigate(pages.indexOf(target))
}
$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1)
$('finish-quick').onclick=async()=>{
 if(quickDone(page)){await step(1);return}
 const next=quickWaiting(page)[0]
 if(next){
  showPriority=true;filter=false;render();choose(next,true)
  if(view!=='source')loadImage('source')
  return
 }
 if(view!=='source'||!ready){loadImage('source');status('Check the source, then finish');return}
 page.quick_review=triage.version
 change(false,true)
 if(await persist()){
  const next=quickPages().find(p=>!quickDone(p))
  if(next)await navigate(pages.indexOf(next))
  else openQuick()
 }
}
$('clean').onclick=()=>loadImage('clean');$('source').onclick=()=>loadImage('source')
$('priority').onclick=()=>{showPriority=true;filter=false;render();lines.scrollTop=0}
$('checks').onclick=()=>{showPriority=false;filter=true;selected=waiting(page)[0]||selected;render();lines.scrollTop=0}
$('all').onclick=()=>{showPriority=false;filter=false;render();choose(selected,true)}
$('add').onclick=()=>{
 const s={id:crypto.randomUUID(),text:'',checked:false,flagged:true,kind:'note',box:[...selected.box]}
 page.segments.splice(page.segments.indexOf(selected)+1,0,s);selected=s;filter=false;showPriority=false;render();choose(s,true);toggleDraw(true);change()
}
$('approve').onclick=async()=>{
 if(waiting(page).length){filter=true;selected=waiting(page)[0];render();choose(selected,true);if(view!=='source')loadImage('source');return}
 if(filter){filter=false;render();lines.scrollTop=0;return}
 if(!confirm('I compared the complete transcription with the photograph, including every amount and instruction. Approve this page as a pilot reference?'))return
 page.approved=true;change(true)
 if(await persist()){
  const i=pages.indexOf(page),next=pages.findIndex((p,n)=>!p.approved&&n>i)
  await navigate(next<0?pages.findIndex(p=>!p.approved):next)
 }
}
function toggleDraw(on){
 if(on)closeDetail();drawing=on;start=null;frame.style.touchAction=on?'none':'manipulation'
 frame.style.cursor=on?'crosshair':'pointer';$('adjust').textContent=on?'Drag a box · Cancel':'Redraw region'
 if(!on)display()
}
$('adjust').onclick=()=>toggleDraw(!drawing)
function point(e){let r=frame.getBoundingClientRect();return [(e.clientX-r.x)/r.width,(e.clientY-r.y)/r.height].map(x=>Math.max(0,Math.min(1,x)))}
function rectangle(e){let [x,y]=point(e),[a,b]=start;return [Math.min(x,a),Math.min(y,b),Math.abs(x-a),Math.abs(y-b)]}
frame.onpointerdown=e=>{
 if(!ready)return
 if(drawing){frame.setPointerCapture(e.pointerId);start=point(e);return}
 let [x,y]=point(e)
 const hits=page.segments.filter(({box:[a,b,w,h]})=>a<=x&&x<=a+w&&b<=y&&y<=b+h)
 hits.sort((a,b)=>a.box[2]*a.box[3]-b.box[2]*b.box[3])
 if(hits.length){if((filter&&!pending(hits[0]))||(showPriority&&!quickLines(page).has(hits[0].id))){filter=false;showPriority=false;render()} choose(hits[0],true)}
}
frame.onpointermove=e=>{if(start)showBox(rectangle(e))}
frame.onpointerup=e=>{
 if(!start)return
 let b=rectangle(e)
 if(b[2]>.005&&b[3]>.005){selected.box=b;selected.checked=false;change();render()}
 toggleDraw(false)
}
frame.onpointercancel=()=>toggleDraw(false)
function dialog(title){
 const d=$('inside');d.replaceChildren(el('h2',title));$('modal').showModal();$('modal').scrollTop=0;return d
}
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.parentElement.close())
function photoRow(p,caption,action){
 const b=el('button',null,'page'),im=el('img')
 im.src='/thumb/'+p.id+'.jpg';im.alt='';im.loading='lazy'
 const heading=el('b',p.title==='IMG_'+p.id?(p.segments[0]?.text||p.title).slice(0,72):p.title)
 b.append(im,el('span','IMG_'+p.id),heading,el('div',null,'grow'),el('span',caption))
 b.onclick=async()=>{if(await persist()){$('modal').close();action()}}
 return b
}
function openQuick(){
 const current=quickPages(), done=current.filter(quickDone).length
 if(!current.length){
  const d=dialog('Quick review')
  d.append(el('p','No family questions at this stage. '+(triage.ai_reviewed?.length||0)+' photos have source checks recorded by Codex.'))
  return
 }
 const d=dialog('Quick review')
 d.append(el('p',done===current.length?'The starter review is complete. You can stop here.':
  current.length+' photos to start with, including two spot checks. Each finished check is saved separately from full approval.'))
 for(const p of current){
  const info=entry(p), remain=quickWaiting(p).length
  const caption=quickDone(p)?'✓ Checked':info.spot_check?'Spot check':remain?remain+' focused '+(remain===1?'line':'lines'):'Photo check'
  d.append(photoRow(p,caption,()=>{quickMode=true;navigate(pages.indexOf(p))}))
 }
 if(done<current.length){
  const go=el('button',done?'Continue quick review':'Start quick review','primary')
  go.onclick=async()=>{if(await persist()){$('modal').close();quickMode=true;navigate(pages.indexOf(current.find(p=>!quickDone(p))))}}
  d.insertBefore(go,d.children[2])
 }
 const count=el('p',done+' of '+current.length+' quick checks finished.','quick-progress')
 d.append(count)
}
$('quick').onclick=openQuick
$('browse').onclick=()=>{
 const d=dialog('Browse photos'), search=el('input'), list=el('div')
 search.type='search';search.placeholder='Find a photo, recipe or ingredient';search.setAttribute('aria-label','Find a photo, recipe or ingredient')
 d.append(search,list)
 function update(){
  list.replaceChildren()
  const terms=search.value.toLowerCase().trim().split(/\s+/)
  for(const p of pages){
   const haystack=[p.id,p.title,...p.segments.map(s=>s.text)].join(' ').toLowerCase()
   if(!terms.every(term=>haystack.includes(term)))continue
   const caption=p.approved?'✓ Approved':entry(p)?.priority?'Review suggested':'Draft'
   list.append(photoRow(p,caption,()=>{quickMode=false;navigate(pages.indexOf(p))}))
  }
  if(!list.children.length)list.append(el('p','No matching photos.','empty'))
 }
 search.oninput=update;update();search.focus()
}
$('notes').onclick=()=>{
 const d=dialog('Family notes'),t=el('textarea'),b=el('button','Done','primary')
 const review=page.ai_review
 if(review){
  d.append(el('h3','Codex source check'),el('p',review.note))
  if(review.companions.length)d.append(el('p','Related photos '+review.companions.map(id=>'IMG_'+id).join(', ')))
  for(const estimate of review.estimates){
   const a=el('a','Research source');a.href=estimate.url;a.target='_blank';a.rel='noreferrer noopener'
   d.append(el('p',estimate.proposal),a)
  }
 }
 t.value=page.comment;t.placeholder='Add a name, a possible pairing, or a detail to investigate…';t.oninput=()=>{page.comment=t.value;change()}
 b.onclick=()=>{$('modal').close();persist()};d.append(t,b);t.focus()
}
$('help').onclick=()=>{
 const d=dialog('Reviewing a photograph')
 for(let p of ['Choose a line or tap the writing on the photo. The outline shows its approximate region. Source uses the original pixels, straightened for alignment. Restored adds gentle lighting correction.','Correct the text in place. Keep unusual amounts as written. Use [illegible] or [clipped] for text the photo cannot resolve. Use Redraw region and drag to refine the highlight.','Select Check amount while looking at the source to verify each critical reading. Confirm clears a flag. Leave doubtful passages marked Unsure and move to another photo.','All lines shows the entire page. Approve only after comparing the full transcription against the photo. Edits reopen approved pages. Changes are saved on this Mac.'])d.append(el('p',p))
}
$('zoom').onclick=()=>{let im=$('light').querySelector('img');im.src=photo.src;im.className='';im.onclick=()=>im.classList.toggle('big');$('light').showModal();$('light').scrollTop=0}
window.onresize=()=>document.querySelectorAll('.row textarea').forEach(size)
fetch('/api/pages').then(r=>r.json()).then(data=>{pages=data.pages
 // Older running review servers may still send the two editorial markers.
 for(const p of pages){
  for(const s of p.segments)s.text=s.text.replace(/ *\[crossed out\] */gi,' ')
 }
 token=data.token;triage=data.triage
 const id=location.hash.slice(1), requested=new URLSearchParams(location.search).has('quick')
 $('quick').hidden=!triage
 quickMode=Boolean(requested&&triage?.starter.includes(id))
 const index=pages.findIndex(p=>p.id===id)
 navigate(Math.max(0,index)).then(()=>{if(requested&&!quickMode&&triage)openQuick()})}).catch(()=>status('Cannot open archive',true))
