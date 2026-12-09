const { chromium } = require("playwright");
const fs = require("fs");

const URL = process.argv[2];
const OUT = process.argv[3] || "cap";

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const exe = process.env.PW_CHROME || null;
  const browser = await chromium.launch(exe ? { headless: true, executablePath: exe } : { headless: true });
  const ctx = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
  });
  const page = await ctx.newPage();

  const js = [];
  const bodies = {};
  const errors = [];

  page.on("response", async (r) => {
    const u = r.url();
    try {
      if (/\.js(\?|$)/.test(u)) {
        const t = await r.text();
        js.push({ url: u, len: t.length });
        bodies[u] = t;
      }
    } catch {}
  });
  page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));

  await page.goto(URL, { waitUntil: "load", timeout: 60000 });
  await page.waitForTimeout(20000);

  // 主动在页面里点一下开始，触发懒加载
  try {
    await page.mouse.click(640, 400);
    await page.waitForTimeout(6000);
    await page.mouse.click(640, 400);
    await page.waitForTimeout(6000);
  } catch {}

  fs.writeFileSync(`${OUT}/js_index.json`, JSON.stringify(js, null, 1));
  fs.writeFileSync(`${OUT}/errors.json`, JSON.stringify(errors, null, 1));
  const dir = `${OUT}/js`;
  fs.mkdirSync(dir, { recursive: true });
  let total = 0;
  for (const [u, t] of Object.entries(bodies)) {
    const name = u.split("/").pop().split("?")[0];
    fs.writeFileSync(`${dir}/${name}`, t);
    total++;
  }
  console.log("js files:", js.length, "saved:", total);
  console.log("largest:");
  js.sort((a, b) => b.len - a.len).slice(0, 12).forEach((j) => console.log("  " + String(j.len).padStart(9) + "  " + j.url.split("/").pop()));
  console.log("errors:", errors.slice(0, 6));
  await browser.close();
})();
