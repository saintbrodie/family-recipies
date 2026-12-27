'use strict'
const $=id=>document.getElementById(id), el=(tag,text,cls)=>{let a=document.createElement(tag);if(text!=null)a.textContent=text;if(cls)a.className=cls;return a}
let pages,token,page,selected,filter=false,view='source',drawing=false,start=null,dirty=false,inflight=false,failed=false,timer,ready=false
const photo=$('photo'), frame=$('frame'), box=$('box'), lines=$('lines')
const critical=s=>s.kind==='ingredient'||/[\d¼½¾⅛⅜⅝⅞⅓⅔°]|\b(cups?|tablespoons?|teaspoons?|minutes?|hours?|overnight|degrees?|ounce[s]?|pounds?|boil|bake|until|simmer|heat|tsp|tbsp)\b/i.test(s.text)
const pending=s=>s.flagged||!s.text.trim()||(critical(s)&&!s.checked)
const waiting=p=>p.segments.filter(pending)
function status(text,error=false){$('save').textContent=text;$('save').className=error?'error':''}
function change(approval=false){
 if(!approval)page.approved=false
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
 $('notes').textContent=page.comment?'Notes •':'Notes'
 $('approve').textContent=page.approved?'Approved ✓':count?'Next check →':'Approve page'
 $('approve').disabled=page.approved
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
 $('checks').classList.toggle('active',filter);$('all').classList.toggle('active',!filter)
 let visible=page.segments.filter(s=>!filter||pending(s))
 if(!visible.length)lines.append(el('p','All checks complete. Review all lines before approving.','empty'))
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
    if(s.flagged&&!confirm('Does this reading match the source, including any missing or illegible text you marked?'))return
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
 closeDetail();page=pages[index];filter=false;selected=page.segments[0];toggleDraw(false)
 $('name').value=page.title;$('kind').textContent=({print:'Printed recipe',sheet:'Handwritten sheet',card:'Handwritten card',cover:'Booklet cover'})[page.kind]+'   /   Pilot review'
 $('hint').textContent=/crossed-out/i.test(page.hint)?'':page.hint;$('imgid').textContent='IMG_'+page.id+'.JPG'
 $('counter').textContent=(index+1)+' / '+pages.length
 $('prev').disabled=index===0;$('next').disabled=index===pages.length-1
 history.replaceState(null,'','#'+page.id)
 loadImage('source');render();lines.scrollTop=0
}
$('name').oninput=e=>{page.title=e.target.value;change()}
$('prev').onclick=()=>navigate(pages.indexOf(page)-1);$('next').onclick=()=>navigate(pages.indexOf(page)+1)
$('clean').onclick=()=>loadImage('clean');$('source').onclick=()=>loadImage('source')
$('checks').onclick=()=>{filter=true;selected=waiting(page)[0]||selected;render();lines.scrollTop=0}
$('all').onclick=()=>{filter=false;render();choose(selected,true)}
$('add').onclick=()=>{
 const s={id:crypto.randomUUID(),text:'',checked:false,flagged:true,kind:'note',box:[...selected.box]}
 page.segments.splice(page.segments.indexOf(selected)+1,0,s);selected=s;filter=false;render();choose(s,true);toggleDraw(true);change()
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
 if(hits.length){if(filter&&!pending(hits[0])){filter=false;render()} choose(hits[0],true)}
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
$('browse').onclick=()=>{
 const d=dialog('Pilot photographs')
 pages.forEach((p,n)=>{
  let b=el('button',null,'page'),im=el('img');im.src='/thumb/'+p.id+'.jpg';im.alt='';im.loading='lazy'
  b.append(im,el('span',p.id),el('b',p.title),el('div',null,'grow'),el('span',p.approved?'✓ Approved':waiting(p).length+' checks'))
  b.onclick=()=>{$('modal').close();navigate(n)};d.append(b)
 })
}
$('notes').onclick=()=>{
 const d=dialog('Family notes'),t=el('textarea'),b=el('button','Done','primary')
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
 token=data.token;navigate(Math.max(0,pages.findIndex(p=>p.id===location.hash.slice(1))))}).catch(()=>status('Cannot open archive',true))
