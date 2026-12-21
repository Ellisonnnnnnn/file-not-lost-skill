// Render project-local previews in fresh browser contexts. No persistent profile or external requests.
const fs = require("node:fs");
const path = require("node:path");
const {fileURLToPath} = require("node:url");
const os = require("node:os");
const {chromium} = require(require.resolve("playwright", {paths: [
  __dirname, path.join(os.homedir(), ".cache/codex-runtimes/codex-primary-runtime/dependencies/node")
]}));
const {root, jobs} = JSON.parse(fs.readFileSync(0, "utf8"));

async function capture(browser, job) {
  const context = await browser.newContext({viewport: {width: 1280, height: 800},
    deviceScaleFactor: 0.5, reducedMotion: "reduce", serviceWorkers: "block", acceptDownloads:false});
  try {
    await context.route("**/*", route => {
      try {
        const file = fs.realpathSync(fileURLToPath(route.request().url()));
        if (file.startsWith(root + path.sep)) return route.continue();
      } catch {}
      return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(4500);
    const errors = [];
    page.on("pageerror", err => errors.push(err.message));
    await page.goto(job.url, {waitUntil:"load", timeout:10000});
    for (const step of job.steps || []) await page.locator(step).click();
    if (job.ready) await page.locator(job.ready).first().waitFor({state:"visible"});
    await page.evaluate(async () => {
      await Promise.race([document.fonts.ready, new Promise(resolve => setTimeout(resolve, 1800))]);
      const finite = document.getAnimations().filter(a => a.effect?.getTiming().iterations !== Infinity);
      await Promise.race([Promise.allSettled(finite.map(a => a.finished)),
                          new Promise(resolve => setTimeout(resolve, 1500))]);
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    });
    await page.waitForTimeout(200);
    if (errors.length) throw new Error(errors[0]);
    if (page.url() !== job.url && new URL(page.url()).href !== new URL(job.url).href)
      throw new Error("预览发生跳转 " + page.url());
    const problem = await page.evaluate(({key, ready}) => {
      const text = (document.body?.innerText || "").trim();
      if (!text && !document.querySelector("canvas,svg,img,video,iframe")) return "空白页";
      if (/^(loading[\s.…]*|加载中[\s.…]*|404\b.*|500\b.*|无法访问此站点.*|页面加载失败.*)$/i.test(text))
        return "页面未就绪";
      if (ready || !key || key.startsWith("@")) return "";
      if (key.startsWith("#")) {
        const node = document.getElementById(decodeURIComponent(location.hash.slice(1)));
        if (node && node.getClientRects().length) return "";
      }
      const active = [...document.querySelectorAll("[data-map-route],[data-route],a[href]")].find(el =>
        [el.dataset.mapRoute, el.dataset.route, el.getAttribute("href")].includes(key) &&
        el.matches(".active,.selected,[aria-current=page],[aria-selected=true],[aria-pressed=true]"));
      return active ? "" : "缺少可见的目标锚点或选中态，请配置 ready 选择器";
    }, job);
    if (problem) throw new Error(problem);
    const bytes = await page.screenshot({type:"jpeg", quality:80, animations:"disabled", timeout:6000});
    const blank = await page.evaluate(async data => {
      const image = new Image();
      image.src = "data:image/jpeg;base64," + data;
      await image.decode();
      const ctx = document.createElement("canvas").getContext("2d");
      ctx.drawImage(image, 0, 0, 300, 150);
      const pixels = ctx.getImageData(0,0,300,150).data;
      return !pixels.some((v,i) => i % 4 !== 3 && Math.abs(v-pixels[i%4]) > 8);
    }, bytes.toString("base64"));
    if (blank) throw new Error("纯色截图");
    return {data:bytes.toString("base64")};
  } finally { await context.close(); }
}

(async () => {
  let browser;
  try { browser = await chromium.launch({headless:true}); }
  catch { browser = await chromium.launch({channel:"chrome",headless:true}); }
  try {
    const results = [];
    for (const job of jobs) {
      try { results.push(await capture(browser, job)); }
      catch (err) { results.push({error:String(err.message).split("\n")[0]}); }
    }
    process.stdout.write(JSON.stringify(results));
  } finally { await browser.close(); }
})().catch(err => {console.error(err.message); process.exitCode = 1;});
