const assert = require('node:assert/strict');
const {chromium} = require(require.resolve('playwright', {paths:[
  __dirname, require('node:os').homedir()+'/.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
]}));
const [empty, routes] = process.argv.slice(2);
(async()=>{
  const browser = await chromium.launch().catch(()=>chromium.launch({channel:'chrome'}));
  try {
    const page=await browser.newPage({viewport:{width:1350,height:1020},deviceScaleFactor:0.8});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.setDefaultTimeout(3500);
    const shot = name=>process.env.LAYOUT_SHOTS && page.screenshot({path:process.env.LAYOUT_SHOTS+'/'+name+'.png'});
    await page.goto(empty);
    assert.equal(await page.locator('.sempty').count(),6);
    assert.equal(await page.locator('.d-card').count(),0);
    assert.equal(await page.locator('.rail a.on').getAttribute('href'),'#s1');
    await shot('empty');
    for(let i=1;i<=6;i++){
      const s=page.locator('#s'+i),h=s.locator('.shead');
      assert.equal(await h.locator('.chev').count(),i>3?1:0);
      if(i>3){
        assert.equal(await h.getAttribute('aria-expanded'),'false');
        assert.equal((await s.locator('.sec-body').boundingBox()).height,0);
        await h.click();
        await page.waitForTimeout(380);
        assert.equal(await h.getAttribute('aria-expanded'),'true');
      }
      assert(await s.locator('.sempty').evaluate(el=>{
        const style=getComputedStyle(el);
        return style.borderTopStyle==='none' && style.justifyContent==='center' && el.offsetHeight>0;
      }));
    }
    await page.goto(routes);
    const heights=await page.locator('#s2 .d-card').evaluateAll(els=>els.map(el=>el.offsetHeight));
    assert.equal(heights.length,4);
    assert.equal(new Set(heights).size,1);
    assert.equal(await page.locator('.d-card .map-details').count(),0);
    assert.equal(await page.locator('#s2 .map-trigger').count(),3);
    const lead=page.locator('#s1 .d-card');
    const height=(await lead.boundingBox()).height;
    assert(height<200);
    await shot('routes');
    await page.locator('#s1 .map-trigger').click();
    assert.equal(await page.locator('dialog[open] .map-details a').count(),7);
    assert.equal(await page.locator('.map-details h3').count(),2);
    assert.equal(await page.locator('.dfan.on').count(),0);
    await shot('details');
    await page.keyboard.press('Escape');
    await page.locator('#s1 .d-bar').click();
    await page.locator('.dfan.on .dfan-item').first().waitFor();
    await page.keyboard.press('Escape');
    await page.locator('.dfan.in').waitFor({state:'detached'});
    assert.equal((await lead.boundingBox()).height,height);
    await page.setViewportSize({width:390,height:840});
    await page.locator('#s2 .map-trigger').first().click();
    assert.equal(await page.locator('dialog[open] .map-details a').count(),2);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.locator('dialog button').click();
    assert.deepEqual(errors,[]);
  } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
