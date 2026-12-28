// Offline browser check. Run with Playwright installed or with its folder on NODE_PATH.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const site=pathToFileURL(process.cwd()+'/exports/private/').href;
  const page=await browser.newPage({viewport:{width:1320,height:950}});
  page.setDefaultTimeout(4000);
  let errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>errors.push([r.url(),r.failure()]));
  await page.route('https://**/*',r=>r.abort());
  const open=path=>page.goto(site+path);
  const width=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),page.url());
  await open('index.html');
  assert.equal(await page.locator('main h1').textContent(),'The Cards We Keep');
  assert.match(await page.locator('.home-intro').textContent(),/Dorothy Preston.*1977/s);
  await page.locator('.home-photo img').evaluate(img=>img.decode());
  const nav=page.getByRole('navigation',{name:'Main'});
  assert.deepEqual(await nav.getByRole('link').allTextContents(),['Home','Recipes']);
  await page.getByRole('link',{name:'Browse all recipes'}).click();
  await page.locator('.card').first().waitFor();
  assert.equal(await page.locator('#featured, #needs-help').count(),0);
  await page.screenshot({path:'cache/catalog-desktop.png'});
  const total=await page.locator('#data').evaluate(e=>JSON.parse(e.textContent).rows.length);
  assert(total>=19);
  assert.equal(await page.locator('.card').count(),12);
  await page.locator('#pager a').last().click();
  await page.waitForFunction(()=>location.hash.includes('page=2'));
  assert.equal(await page.locator('.card').count(),Math.min(12,total-12));
  await page.locator('#q').fill('oleo');
  assert(await page.locator('.card').count()>=1);
  await page.locator('.card[href*="recipes/icing.html"]').first().click();
  assert(await page.locator('#icing').isVisible());
  await page.locator('.back').click();
  assert.equal(await page.locator('#q').inputValue(),'oleo');
  await page.locator('#q').fill('Dorothy Preston');
  assert.equal(await page.locator('.card').count(),2);
  await page.locator('#category-pills .pill[data-category="Desserts"]').click();
  assert.equal(await page.locator('.card h2').textContent(),'Rose Ann’s Bakeless Cake');
  await page.locator('#clear').click();
  await page.selectOption('#format','Printed');
  assert(await page.locator('.card').count()>=4);
  await page.selectOption('#person','rose-ann');
  assert(await page.locator('.empty').isVisible());
  await page.locator('#clear').click();
  await page.locator('#category-pills .pill[data-category="Desserts"]').click();
  assert.equal(await page.locator('#category').inputValue(),'Desserts');
  await page.locator('#clear').click();
  await page.locator('#text-size').click();
  assert(await page.evaluate(()=>document.documentElement.classList.contains('large-text')));
  await nav.getByRole('link',{name:'Home'}).click();
  assert(await page.evaluate(()=>document.documentElement.classList.contains('large-text')));
  await open('Authors.html');
  await page.screenshot({path:'cache/catalog-authors.png'});
  await page.locator('#dorothy-preston a').click();
  assert.equal(await page.locator('.card').count(),2);
  await page.locator('a[href*="sloppy-joes"]').click();
  assert.equal(await page.locator('.grid').evaluate(e=>getComputedStyle(e).display),'grid');
  assert(await page.locator('#print-recipe').isVisible());
  assert(await page.locator('#share-recipe').isVisible());
  const firstIng=page.locator('article .grid ul li').first();
  await firstIng.click({position:{x:10,y:10}});
  assert.equal(await firstIng.getAttribute('aria-checked'),'true');
  await firstIng.click({position:{x:10,y:10}});
  assert.equal(await firstIng.getAttribute('aria-checked'),'false');
  await page.locator('.card-preview').click();assert(await page.locator('dialog').isVisible());
  assert.equal(await page.locator('#dialog-count').textContent(),'Card 1 of 2');
  await page.locator('#dialog-next').click();
  assert.equal(await page.locator('#dialog-count').textContent(),'Card 2 of 2');
  await page.locator('dialog img').evaluate(img=>img.decode());
  await page.keyboard.press('Escape');
  await page.locator('[data-refs="0518-06"]').click();
  assert.equal(await page.locator('.source').first().evaluate(e=>getComputedStyle(e).display),'grid');
  assert(await page.locator('#line-0518-06.hit').isVisible());
  await page.locator('figure[data-photo="0518"]').click();assert(await page.locator('dialog').isVisible());
  await page.locator('dialog img').evaluate(img=>img.decode());
  await page.keyboard.press('Escape');
  await open('Fairmont.html#cheese-ball');await page.waitForSelector('#cheese-ball');
  await open('index.html#q=oleo');
  await page.waitForURL('**/Fairmont.html#q=oleo');
  assert.equal(await page.locator('#q').inputValue(),'oleo');
  await page.setViewportSize({width:375,height:800});
  for(const path of ['index.html','Fairmont.html','Authors.html','Story.html']){
   await open(path);await width();
   if(path==='Fairmont.html')await page.screenshot({path:'cache/catalog-mobile.png'});
  }
  let count=0;
  for(const name of fs.readdirSync('exports/private/recipes').filter(n=>n.endsWith('.html'))){
   await open('recipes/'+name);await width();
   await page.evaluate(()=>Promise.all([...document.querySelectorAll('figure img')].map(img=>img.decode())));
   count+=await page.evaluate(()=>{
    for(const line of document.querySelectorAll('[data-boxes]')){
     if(JSON.parse(line.dataset.boxes).some(([, , width, height])=>height>.32||width*height>.24))throw Error(line.id);
    }
    for(const b of document.querySelectorAll('[data-refs]')){
     b.click();const refs=b.dataset.refs.split(' ');
     const highlights=refs.reduce((count,id)=>{
      const line=document.getElementById('line-'+id);
      const figure=line.closest('.source').querySelector('figure');
      return count+(figure.dataset.withheld?0:JSON.parse(line.dataset.boxes).filter(box=>box[0]<Number(figure.dataset.edge)).length);
     },0);
     if(document.querySelectorAll('.hit').length!==refs.length||document.querySelectorAll('figure i').length!==highlights)throw Error(b.dataset.refs);
    }
    return document.querySelectorAll('[data-refs]').length
   });
   await width();
  }
  if(total>19){
   await open('recipes/amish-cake.html');
   const preview=page.locator('.recipe-header .card-preview img');
   assert(await preview.evaluate(async img=>{await img.decode();return img.clientHeight>=140&&getComputedStyle(img).objectFit==='cover'}));
   assert.match(await page.locator('link[rel="stylesheet"]').getAttribute('href'),/kitchen-[0-9a-f]{12}\.css$/);
   assert.equal(await page.locator('.recipe-header aside').count(),0);
   assert.match((await page.locator('.grid ul').allTextContents()).join(' '),/1 \(20-oz\) can crushed pineapple.*8 oz brick-style cream cheese/);
   assert((await page.locator('.grid ol li').count())>=5);
   assert(await page.locator('.grid ol .tag').first().isVisible());
   await page.locator('.grid ol .tag').first().click();
   assert.equal(await page.locator('.recipe-notes').count(),1);
   assert(await page.locator('.recipe-notes p:target').isVisible());
   assert.equal(await page.locator('.recipe-notes a[href*="speedy-pineapple-cake"]').count(),1);
   await page.getByRole('button',{name:'Card back ↗'}).click();
   assert.equal(await page.locator('#dialog-count').textContent(),'Card 2 of 2');
   await page.locator('dialog img').evaluate(img=>img.decode());
   await page.keyboard.press('Escape');
   await open('recipes/bee-sting-cake.html');
   assert.match(await page.locator('article > .grid ol').last().textContent(),/Spoon in the batter.*Bake according.*Cool the layers/);
   assert(await page.locator('.card-preview img').evaluate(img=>getComputedStyle(img).objectFit==='cover'));
   await open('recipes/bakeless-1974.html');
   assert.equal(await page.locator('article h1').textContent(),'No-Bake Pineapple Wafer Cake');
   await open('recipes/baked-cod-or-haddock.html');
   assert.equal(await page.locator('a[href*="foodsafety.gov"], .recipe-header aside').count(),0);
   assert.match(await page.locator('.grid ol').textContent(),/145°F/);
   await open('recipes/broccoli-casserole.html');
   assert.equal(await page.locator('figure[data-photo]').count(),5);
   assert.match(await page.locator('article > .grid ol').textContent(),/breadcrumbs.*30 minutes/);
   await page.evaluate(()=>localStorage.setItem('fairmont-feedback-v1',JSON.stringify({
    favorites:['broccoli-casseroles'],notes:{},received:[]
   })));
   await page.reload();
   await page.getByRole('button',{name:'Favorited'}).waitFor();
   await page.evaluate(()=>localStorage.setItem('fairmont-feedback-v1',JSON.stringify({
    favorites:['img-0440'],notes:{},received:[]
   })));
   await open('Fairmont.html#favorites=1');
   await page.getByText('1 recipe',{exact:true}).waitFor();
   assert.equal(await page.locator('.card h2').textContent(),'Cream Cheese Cookies');
   await page.locator('.card').click();
   assert.equal(await page.locator('#favorite').getAttribute('aria-pressed'),'true');
   await page.locator('#favorite').click();
   await page.getByText('Removed from Favorites.').waitFor();
   await page.locator('.back').click();
   await page.getByText('0 recipes',{exact:true}).waitFor();
  }
  assert.deepEqual(errors,[]);console.log('Catalog passed, '+count+' source links checked.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
