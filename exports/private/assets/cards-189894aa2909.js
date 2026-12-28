'use strict';

function element(tag,cls,text){
 const e=document.createElement(tag);
 if(cls)e.className=cls;
 if(text)e.textContent=text;
 return e;
}

function recipeCard(recipe, {from='', heading='h2', favorite=false}={}){
 const card=element('a','card');
 card.href='recipes/'+recipe.id+'.html'+(from?'?from='+encodeURIComponent(from):'');
 const img=element('img');
 img.src='assets/thumb-'+recipe.id+'.jpg';img.alt='';img.loading='lazy';
 const copy=element('div','copy');
 copy.append(element('small','',recipe.category),element(heading,'',recipe.title),element('span','caption',recipe.caption));
 if(favorite)copy.append(element('span','saved-star','★ Favorite'));
 card.append(img,copy);
 return card;
}
