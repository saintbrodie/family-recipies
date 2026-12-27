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
