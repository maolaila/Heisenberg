/**
 * 用 Playwright 打开真实试玩页，抓：
 *  1. 全部网络请求 URL（含 pack 的真实路径规则）
 *  2. console 错误（看反盗版是否发作）
 *  3. 页面里 window 上的关键对象（Annin / 倒序域名 / 是否调 Jscrambler）
 *
 * 用法: node capture.js <url> <outDir>
 */

const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const URL = process.argv[2];
const OUT = process.argv[3] || "capture";

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const exe = process.env.PW_CHROME || null;
  const browser = await chromium.launch(
    exe ? { headless: true, executablePath: exe } : { headless: true }
  );
  const ctx = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    userAgent:
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
  });
  const page = await ctx.newPage();

  const reqs = [];
  const resps = [];
  const errors = [];
  const consoles = [];

  page.on("request", (r) => {
    reqs.push({ url: r.url(), type: r.resourceType(), method: r.method() });
  });
  page.on("response", async (r) => {
    try {
      resps.push({ url: r.url(), status: r.status(), len: r.headers()["content-length"] || "" });
    } catch {}
  });
  page.on("console", (m) => {
    if (m.type() === "error" || m.type() === "warning") consoles.push(`${m.type()}: ${m.text()}`);
  });
  page.on("pageerror", (e) => errors.push(String(e)));

  try {
    await page.goto(URL, { waitUntil: "load", timeout: 60000 });
    await page.waitForTimeout(12000);
  } catch (e) {
    errors.push("goto: " + String(e).slice(0, 200));
  }

  // 抓 window 上的关键痕迹
  let probes = {};
  try {
    probes = await page.evaluate(() => {
      const out = {};
      try {
        out.hasAnnin = typeof Annin !== "undefined";
        if (out.hasAnnin) out.anninKeys = Object.keys(Annin).slice(0, 40);
        out.hasSendJscrambler = typeof window.SendJscramblerLog === "function";
        out.title = document.title;
        out.canvas = !!document.getElementById("GameCanvas");
      } catch (e) {
        out.err = String(e).slice(0, 200);
      }
      return out;
    });
  } catch (e) {
    probes = { evalError: String(e).slice(0, 200) };
  }

  await page.screenshot({ path: path.join(OUT, "shot.png"), fullPage: false }).catch(() => {});
  fs.writeFileSync(path.join(OUT, "requests.json"), JSON.stringify(reqs, null, 1));
  fs.writeFileSync(path.join(OUT, "responses.json"), JSON.stringify(resps, null, 1));
  fs.writeFileSync(path.join(OUT, "console.json"), JSON.stringify({ consoles, errors }, null, 1));
  fs.writeFileSync(path.join(OUT, "probes.json"), JSON.stringify(probes, null, 1));

  const files = reqs.filter((r) => /\.(json|js|cconb|bin|png|mp3|atlas|plist)$/.test(r.url));
  console.log("requests:", reqs.length, " files:", files.length);
  console.log("probes:", JSON.stringify(probes).slice(0, 600));
  console.log("errors:", errors.slice(0, 5));
  console.log("console:", consoles.slice(0, 8));

  await browser.close();
})();
