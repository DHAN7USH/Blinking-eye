const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const output='tests/sakura/';
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME,args:['--disable-background-networking']});
  try {
    const page=await browser.newPage({viewport:{width:1440,height:900}});
    const errors=[];
    page.on('pageerror',e=>{errors.push(e.message); console.log(e.message)});
    page.on('console',msg=>{if(msg.type()==='error') console.log(msg.text())});
    await page.goto(process.argv[2]||'http://127.0.0.1:8765/');
    await page.waitForFunction(()=>document.querySelector('#info').textContent.includes('cells'));
    const key=k=>page.keyboard.press(k);
    const screen=name=>page.screenshot({path:output+name+'.png'});
    const wait=ms=>page.waitForTimeout(ms);
    const measure=async(ms=2300)=>page.evaluate(async(ms)=>{
      const canvas=document.querySelector('#stage');
      let count=0;
      const watch=new MutationObserver(()=>count++);
      watch.observe(canvas,{attributes:true,attributeFilter:['style']});
      const t=performance.now();
      await new Promise(r=>setTimeout(r,ms));
      watch.disconnect();
      return (count*1000/(performance.now()-t)).toFixed(1);
    },ms);
    console.log('Measured assembly fps',await measure(5600));
    await screen('assembled');
    await key('Space');
    console.log('Measured stage fps during blink',await measure());
    await wait(300);
    await key('p'); await screen('stage');
    const visible=()=>page.locator('#stage').evaluate(el=>el.classList.contains('with-petals'));
    assert(await visible());
    await key('c'); await wait(150); assert(!await visible()); await screen('browser-off');
    await key('c'); await wait(150); assert(await visible()); await screen('browser-on');
    await key('h'); assert(await page.isVisible('#panel')); await screen('settings');
    await key('p'); await key('h'); await key('Space'); await wait(930); await screen('blink'); await key('h');
    await key('s'); await wait(400);
    await key('r'); await page.check('#intro'); await wait(1100); await screen('intro'); await wait(1750); await screen('forming');
    await key('f'); await page.waitForFunction(()=>!!document.fullscreenElement);
    await key('Escape'); await wait(300);
    if(await page.evaluate(()=>!!document.fullscreenElement)){
      console.log('Headless Escape did not exit natively'); await key('f');
    }
    await page.waitForFunction(()=>!document.fullscreenElement);
    const saved=page.waitForResponse(r=>r.url().endsWith('/snapshot'));
    await key('s'); const response=await saved; assert(response.ok());
    console.log('Saved',await response.text());
    for(const [key,v] of Object.entries({columns:228,size:.85,brightness:1.2,contrast:1.1,glow:.22,interval:5.5,variation:.7,duration:2.7,zoom:.85,speed:1.3})){
      await page.locator('#'+key).fill(String(v));
      assert.equal(await page.inputValue('#'+key),String(v));
    }
    for(const id of ['auto','intro','camera']) await page.uncheck('#'+id);
    await page.check('#shimmer');
    await page.selectOption('#quality','6');await page.selectOption('#fps','30');
    await page.waitForFunction(()=>document.querySelector('#info').textContent.includes('228'));
    await wait(350); await screen('adjusted');
    await page.click('#reset');
    await page.waitForFunction(()=>document.querySelector('#info').textContent.includes('304'));
    await page.click('#calibrate'); await page.waitForSelector('#trace');
    const r=await page.locator('#trace').boundingBox();
    await page.mouse.move(r.x+310*r.width/1600,r.y+512*r.height/900);
    await page.mouse.down();await page.mouse.move(r.x+310*r.width/1600,r.y+528*r.height/900);await page.mouse.up();
    await screen('calibration');
    await page.click('#restore'); await page.click('#back'); await key('h');
    assert(!await page.isVisible('#panel'));
    assert.deepEqual(errors,[]);
    console.log('Player checks passed');
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
