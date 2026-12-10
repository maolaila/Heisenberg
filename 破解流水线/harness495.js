/**
 * 495 离线 harness（标准第 6 节）
 *
 * 功能：
 *   1. 静态服务器：按原始相对路径提供 495 的全量文件（替换已处理的）
 *   2. 假后端：答 sso-login / fg/req / fg/ 心跳
 *   3. 网络拦截：所有非本地请求一律不发出（记录为 blocked）
 *   4. 无头 Edge + CDP：加载、截图、抓 console、抓异常
 *   5. 指纹采集：0/1/5/10 分钟的引擎方法 toString 哈希
 *   6. 10 分钟长跑：rAF 计数、堆大小、截图哈希
 *
 * 用法：
 *   node harness495.js --mode=treated --domain=localhost --port=18700
 *   node harness495.js --mode=control --domain=mirror  --port=18701
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const url = require('url');
const crypto = require('crypto');
const { spawn } = require('child_process');

// ============================================================ 配置
const GID = 495;
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';
const FILES = path.join(WORK, 'files');
const EVID = path.join(WORK, 'evidence');
const MANIFEST = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));

const args = Object.fromEntries(
  process.argv.slice(2).map(a => a.replace(/^--/, '').split('=')).map(([k, v]) => [k, v || true])
);
const MODE = args.mode || 'treated';         // treated | control
const DOMAIN = args.domain === 'mirror' ? 'mirror.gamehub.test' : 'localhost';
const PORT = parseInt(args.port || (MODE === 'treated' ? '18700' : '18701'), 10);
const DURATION_MIN = parseInt(args.minutes || '10', 10);
const FAST = args.fast === '1';              // 快速模式（用于调试，不做长跑）

const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));

const log = (...a) => console.log(...a);

// ============================================================ 文件索引
// 把 objects/<sha> 映射回 URL 路径
function buildIndex() {
  const idx = new Map();   // urlPath -> localFile
  const manFiles = new Map(MANIFEST.files.map(f => [f.path, f]));

  // 扫 495 的三个站 manifest，建立 url -> object
  for (const site of ['full', 'full-heibao', 'client-en']) {
    const mp = path.join(BASE, 'games', String(GID), site, 'manifest.jsonl');
    if (!fs.existsSync(mp)) continue;
    for (const line of fs.readFileSync(mp, 'utf8').split('\n')) {
      if (!line.trim()) continue;
      let d; try { d = JSON.parse(line); } catch (e) { continue; }
      const u = d.u || ''; const sha = d.sha256 || '';
      if (!u || !sha) continue;
      const m = u.match(/^https?:\/\/[^/]+\/(.+)$/);
      if (!m) continue;
      const rel = m[1].split('?')[0];
      if (idx.has(rel)) continue;
      const obj = path.join(BASE, 'objects', sha.slice(0, 2), sha);
      if (fs.existsSync(obj)) idx.set(rel, { obj, sha, site });
    }
  }
  return { idx, manFiles };
}

// ============================================================ 假后端
const stats = { ssoLogin: 0, fgReq: 0, fgHb: 0, blocked: [], served: 0 };

function jsonResponse(res, obj, code = 200) {
  const body = JSON.stringify(obj);
  res.writeHead(code, {
    'Content-Type': 'application/json; charset=utf-8',
    'Access-Control-Allow-Origin': '*',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
}

function makeServer(idx, manFiles) {
  return http.createServer((req, res) => {
    const u = url.parse(req.url, true);
    let p = decodeURIComponent(u.pathname).replace(/^\/+/, '');

    // ---------- 假后端 ----------
    if (u.pathname.endsWith('/sso-login.api') || u.pathname === '/sso-login.api') {
      stats.ssoLogin++;
      let body = '';
      req.on('data', c => body += c);
      req.on('end', () => {
        jsonResponse(res, {
          code: 0, error: 0, msg: 'ok',
          data: {
            token: 'mock-token-495',
            ssoKey: 'mock-ssokey-495',
            accountId: 495001,
            accountName: 'MockPlayer495',
            balance: 1000000,
            currency: 'USD',
            gameId: GID,
            lang: 'en-US',
            apiId: 2,
            loginFrom: 'trial',
            demo: true,
          },
        });
      });
      return;
    }
    if (u.pathname.endsWith('/fg/req') || u.pathname === '/fg/req') {
      stats.fgReq++;
      let body = '';
      req.on('data', c => body += c);
      req.on('end', () => {
        let parsed = {};
        try { parsed = JSON.parse(body); } catch (e) {}
        jsonResponse(res, {
          code: 0, error: 0, msg: 'ok',
          cmd: parsed.cmd || parsed.command || 'unknown',
          data: {
            balance: 1000000, win: 0, bet: 0, freeSpin: 0,
            result: [], totalWin: 0, gameMode: 0,
          },
        });
      });
      return;
    }
    if (u.pathname.endsWith('/fg/') || u.pathname === '/fg/' || u.pathname === '/fg') {
      stats.fgHb++;
      res.writeHead(204, { 'Access-Control-Allow-Origin': '*' });
      res.end();
      return;
    }
    // login trial / PlusTrial：302 到 /fg/
    if (u.pathname.includes('/PlusTrial/') || u.pathname.includes('/LoginTrial')) {
      res.writeHead(302, { Location: `/fg/?gameId=${GID}&demo=true` });
      res.end();
      return;
    }

    // ---------- 静态文件 ----------
    if (p === '' || p === '/') p = 'index.html';
    const hit = idx.get(p);
    if (hit) {
      stats.served++;
      // 若是被处理过的文件，用 WORK/files 里的版本
      const mf = manFiles.get(p);
      const local = (MODE === 'treated' && mf)
        ? path.join(FILES, p)
        : hit.obj;
      if (fs.existsSync(local)) {
        return serveFile(res, local);
      }
      return serveFile(res, hit.obj);
    }
    // 根路径兜底：给 495 的入口页
    if (p === 'index.html') {
      const page = path.join(BASE, 'games', String(GID), 'page.html');
      if (fs.existsSync(page)) return serveFile(res, page, 'text/html');
    }
    stats.blocked.push(req.url);
    res.writeHead(404); res.end('not found');
  });
}

const MIME = {
  '.js': 'application/javascript', '.json': 'application/json',
  '.html': 'text/html', '.css': 'text/css', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.webp': 'image/webp', '.mp3': 'audio/mpeg',
  '.ttf': 'font/ttf', '.woff': 'font/woff', '.wasm': 'application/wasm',
  '.bin': 'application/octet-stream', '.cconb': 'application/cconb+json',
  '.plist': 'text/xml', '.zip': 'application/zip',
};

function serveFile(res, file, forceType) {
  const ext = path.extname(file).toLowerCase();
  const type = forceType || MIME[ext] || 'application/octet-stream';
  const data = fs.readFileSync(file);
  res.writeHead(200, {
    'Content-Type': type,
    'Access-Control-Allow-Origin': '*',
    'Content-Length': data.length,
  });
  res.end(data);
}

// ============================================================ CDP（极简）
class CDP {
  constructor(wsUrl) { this.wsUrl = wsUrl; this._id = 0; this.events = []; }
  connect() {
    const net = require('net');
    const u = new url.URL(this.wsUrl);
    return new Promise((resolve, reject) => {
      const s = net.createConnection({ host: u.hostname, port: u.port || 80 }, () => {
        const key = crypto.randomBytes(16).toString('base64');
        s.write(`GET ${u.pathname}${u.search || ''} HTTP/1.1\r\n` +
                `Host: ${u.host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n` +
                `Sec-WebSocket-Key: ${key}\r\nSec-WebSocket-Version: 13\r\n\r\n`);
      });
      let buf = Buffer.alloc(0);
      const onData = (d) => {
        buf = Buffer.concat([buf, d]);
        const i = buf.indexOf('\r\n\r\n');
        if (i >= 0) {
          const head = buf.slice(0, i).toString();
          if (!head.includes('101')) { s.destroy(); return reject(new Error('ws handshake: ' + head.slice(0, 100))); }
          s.removeListener('data', onData);
          this.sock = s; this.buf = buf.slice(i + 4); this.s.on('data', () => {});
          s.on('data', (x) => { this.buf = Buffer.concat([this.buf, x]); this._drain(); });
          resolve();
        }
      };
      s.on('data', onData);
      s.on('error', reject);
      this.s = s;
    });
  }
  _drain() {
    while (true) {
      if (this.buf.length < 2) return;
      const b1 = this.buf[0], b2 = this.buf[1];
      let len = b2 & 0x7f, off = 2;
      if (len === 126) { if (this.buf.length < 4) return; len = this.buf.readUInt16BE(2); off = 4; }
      else if (len === 127) { if (this.buf.length < 10) return; len = Number(this.buf.readBigUInt64BE(2)); off = 10; }
      if (this.buf.length < off + len) return;
      const payload = this.buf.slice(off, off + len);
      this.buf = this.buf.slice(off + len);
      try { const m = JSON.parse(payload.toString()); if (m.method) this.events.push(m); } catch (e) {}
    }
  }
  call(method, params) {
    const id = ++this._id;
    const msg = JSON.stringify({ id, method, params: params || {} });
    const data = Buffer.from(msg);
    const mask = crypto.randomBytes(4);
    const masked = Buffer.from(data.map((b, i) => b ^ mask[i % 4]));
    let header;
    if (data.length < 126) header = Buffer.from([0x81, 0x80 | data.length]);
    else if (data.length < 65536) { header = Buffer.alloc(4); header[0] = 0x81; header[1] = 0x80 | 126; header.writeUInt16BE(data.length, 2); }
    else { header = Buffer.alloc(10); header[0] = 0x81; header[1] = 0x80 | 127; header.writeBigUInt64BE(BigInt(data.length), 2); }
    this.s.write(Buffer.concat([header, mask, masked]));
    return new Promise((resolve) => {
      const t = setInterval(() => {
        const hit = this.events.find(e => e.id === id);
        if (hit) { clearInterval(t); resolve(hit); }
      }, 50);
      setTimeout(() => { clearInterval(t); resolve({ error: 'timeout' }); }, 30000);
    });
  }
  close() { try { this.s.destroy(); } catch (e) {} }
}

// ============================================================ 浏览器
function findFreePort(start) {
  const net = require('net');
  return new Promise((resolve) => {
    const tryP = (p) => {
      const s = net.createServer();
      s.once('error', () => tryP(p + 1));
      s.once('listening', () => s.close(() => resolve(p)));
      s.listen(p, '127.0.0.1');
    };
    tryP(start);
  });
}

async function launchEdge(cdpPort, userData) {
  const args = [
    EDGE, '--headless=new',
    `--remote-debugging-port=${cdpPort}`,
    `--user-data-dir=${userData}`,
    '--no-first-run', '--no-default-browser-check',
    '--disable-gpu', '--disable-dev-shm-usage', '--disable-extensions',
    '--no-sandbox', '--disable-features=IsolateOrigins,site-per-process',
    'about:blank',
  ];
  const p = spawn(args[0], args.slice(1), { stdio: 'ignore' });
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 500));
    try {
      const v = await fetchJson(`http://127.0.0.1:${cdpPort}/json/version`);
      if (v && v.webSocketDebuggerUrl) return p;
    } catch (e) {}
  }
  throw new Error('Edge 启动失败');
}

function fetchJson(u) {
  return new Promise((resolve, reject) => {
    http.get(u, (res) => {
      let d = '';
      res.on('data', c => d += c);
      res.on('end', () => { try { resolve(JSON.parse(d)); } catch (e) { reject(e); } });
    }).on('error', reject);
  });
}

function httpPut(u) {
  return new Promise((resolve, reject) => {
    const req = http.request(u, { method: 'PUT' }, (res) => {
      let d = '';
      res.on('data', c => d += c);
      res.on('end', () => { try { resolve(JSON.parse(d)); } catch (e) { resolve({}); } });
    });
    req.on('error', reject);
    req.end();
  });
}

// ============================================================ 指纹
const FP_TARGETS = [
  'cc.Node.prototype.dispatchEvent', 'cc.Node.prototype.setScale',
  'cc.Node.prototype.setPosition', 'cc.Node.prototype.destroy',
  'cc.director.mainLoop', 'cc.director.tick', 'cc.director.runSceneImmediate',
  'cc.game._calculateDT', 'cc.game.step',
  'Function.prototype.apply', 'Function.prototype.call', 'Function.prototype.bind',
];

async function snapshotFingerprint(cdp) {
  const expr = `(function(){
    const out = {};
    ${FP_TARGETS.map(t => `try{const f=${t};out['${t}']=typeof f==='function'?'fn':typeof f;}catch(e){out['${t}']='ERR:'+e.name}`).join('\n')}
    try{
      out['__toStringHashes']={};
      for (const k of Object.keys(out)){
        if (k.startsWith('__')) continue;
        if (out[k]!=='fn') continue;
        const path = k.split('.');
        let o = window;
        for (let i=0;i<path.length-1;i++) o = o[path[i]];
        const f = o[path[path.length-1]];
        const s = Function.prototype.toString.call(f);
        let h=0; for (let i=0;i<s.length;i++){h=(h*31+s.charCodeAt(i))>>>0;}
        out['__toStringHashes'][k]=h.toString(16)+':'+s.length;
      }
    }catch(e){out['__err']=String(e);}
    try{
      out['__native']={
        rAF: typeof window.requestAnimationFrame,
        perfNow: typeof (window.performance&&window.performance.now),
        gbcr: typeof (window.Element&&Element.prototype.getBoundingClientRect),
        fnApply: typeof Function.prototype.apply,
        int8: typeof Int8Array,
      };
    }catch(e){}
    try{
      out['__windowDiff']=Object.keys(window).filter(k=>!/^(webkit|on)/.test(k)).sort();
    }catch(e){}
    return JSON.stringify(out);
  })()`;

  const r = await cdp.call('Runtime.evaluate',
    { expression: expr, returnByValue: true, awaitPromise: false });
  try {
    return JSON.parse(r.result.result.value);
  } catch (e) { return { __parse_error: String(e) }; }
}

async function pageState(cdp) {
  const expr = `(function(){
    const out={};
    try{
      if (window.cc && cc.director && cc.director.getScene){
        const s=cc.director.getScene();
        out.scene=s?s.name:null;
      }
    }catch(e){out.sceneErr=String(e);}
    try{
      out.canvas = !!document.querySelector('canvas');
      const c=document.querySelector('canvas');
      if(c){out.canvasSize=c.width+'x'+c.height;}
    }catch(e){}
    try{
      out.rafCount = window.__rafCount||0;
      out.now = Date.now();
    }catch(e){}
    try{
      if (window.performance && performance.memory)
        out.heap = performance.memory.usedJSHeapSize;
    }catch(e){}
    return JSON.stringify(out);
  })()`;
  const r = await cdp.call('Runtime.evaluate',
    { expression: expr, returnByValue: true });
  try { return JSON.parse(r.result.result.value); } catch (e) { return {}; }
}

async function screenshot(cdp, file) {
  const r = await cdp.call('Page.captureScreenshot', { format: 'png' });
  if (r.result && r.result.data) {
    fs.writeFileSync(file, Buffer.from(r.result.data, 'base64'));
    return true;
  }
  return false;
}

// ============================================================ 主流程
async function main() {
  if (!EDGE) { log('!! 找不到 Edge'); process.exit(1); }

  const outDir = path.join(EVID, MODE === 'treated'
    ? (DOMAIN === 'localhost' ? 'localhost' : 'mirror-domain')
    : 'control-original');
  fs.mkdirSync(outDir, { recursive: true });

  log(`模式=${MODE} 域名=${DOMAIN} 端口=${PORT} 时长=${DURATION_MIN}min`);

  // 1. 起静态 + 假后端
  const { idx, manFiles } = buildIndex();
  log(`文件索引 ${idx.size} 个`);
  const server = makeServer(idx, manFiles);
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));
  log(`服务器 127.0.0.1:${PORT}`);

  // 2. 起浏览器
  const cdpPort = await findFreePort(19200);
  const userData = path.join(require('os').tmpdir(), `bxs495_${MODE}_${Date.now()}`);
  fs.mkdirSync(userData, { recursive: true });
  const edgeProc = await launchEdge(cdpPort, userData);
  log(`Edge 就绪 cdp=${cdpPort}`);

  // 3. 建 tab + 路由拦截
  const tab = await httpPut(`http://127.0.0.1:${cdpPort}/json/new?about:blank`);
  const cdp = new CDP(tab.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.call('Runtime.enable');
  await cdp.call('Page.enable');
  await cdp.call('Log.enable');
  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });

  const consoleLines = [];
  const pageErrors = [];
  const netLog = [];

  // 处理 Fetch（路由拦截）
  const hostFor = (port) => `${DOMAIN === 'localhost' ? 'localhost' : DOMAIN}`;
  const allowPrefix = [
    `http://localhost:${PORT}/`,
    `http://127.0.0.1:${PORT}/`,
    `http://${DOMAIN}:${PORT}/`,
  ];

  (async function pump() {
    while (true) {
      const ev = cdp.events.find(e => e.method === 'Fetch.requestPaused');
      // 简化：轮询处理，改由 timer 做
      await new Promise(r => setTimeout(r, 20));
    }
  })();

  setInterval(async () => {
    while (true) {
      const i = cdp.events.findIndex(e => e.method === 'Fetch.requestPaused');
      if (i < 0) break;
      const ev = cdp.events.splice(i, 1)[0];
      const { requestId, request } = ev.params;
      const u = request.url;
      const ok = allowPrefix.some(p => u.startsWith(p)) ||
                 u.startsWith('data:') || u.startsWith('blob:');
      if (ok) {
        netLog.push({ u, blocked: false });
        await cdp.call('Fetch.continueRequest', { requestId });
      } else {
        netLog.push({ u, blocked: true });
        stats.blocked.push(u);
        await cdp.call('Fetch.failRequest', { requestId, errorReason: 'Aborted' });
      }
    }
  }, 60);

  // 4. 注入 rAF 计数器
  await cdp.call('Page.addScriptToEvaluateOnNewDocument', {
    source: `window.__rafCount=0;
      (function(){const orig=window.requestAnimationFrame;
       window.requestAnimationFrame=function(cb){window.__rafCount++;return orig.call(window,cb);};})();`,
  });

  // 5. 加载页面
  const target = `http://${DOMAIN === 'localhost' ? 'localhost' : DOMAIN}:${PORT}/`;
  log(`加载 ${target}`);
  await cdp.call('Page.navigate', { url: target });
  await new Promise(r => setTimeout(r, 8000));

  // 6. 采集
  const fps = [];
  const states = [];
  const shots = [];
  const minutes = FAST ? [0] : [0, 1, 5, 10];
  const heapAt = {};

  for (const m of minutes) {
    if (m > 0) await new Promise(r => setTimeout(r, m * 60 * 1000 - (minutes[minutes.indexOf(m)-1] || 0) * 60 * 1000));
    const fp = await snapshotFingerprint(cdp);
    fps.push({ minute: m, ...fp });
    const st = await pageState(cdp);
    states.push({ minute: m, ...st });
    if (st.heap) heapAt[m] = st.heap;
    const sf = path.join(outDir, `shot_${m}min.png`);
    const ok = await screenshot(cdp, sf);
    shots.push({ minute: m, file: path.basename(sf), ok });
    log(`  [${m}min] scene=${st.scene} canvas=${st.canvas} raf=${st.rafCount} heap=${st.heap}`);
  }

  // 7. console / 异常
  for (const e of cdp.events) {
    if (e.method === 'Runtime.consoleAPICalled') {
      const t = e.params.type;
      if (t === 'error' || t === 'warning') {
        consoleLines.push({
          type: t,
          text: (e.params.args || []).map(a => a.value || a.description || '').join(' ').slice(0, 300),
        });
      }
    } else if (e.method === 'Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails || {};
      pageErrors.push({
        text: d.text,
        desc: ((d.exception || {}).description || '').slice(0, 300),
      });
    } else if (e.method === 'Log.entryAdded') {
      const l = e.params.entry || {};
      if (l.level === 'error') consoleLines.push({ type: 'log-error', text: (l.text || '').slice(0, 300) });
    }
  }

  // 8. 落盘
  fs.writeFileSync(path.join(outDir, 'fingerprints.json'), JSON.stringify(fps, null, 1), 'utf8');
  fs.writeFileSync(path.join(outDir, 'states.json'), JSON.stringify(states, null, 1), 'utf8');
  fs.writeFileSync(path.join(outDir, 'console.txt'),
    consoleLines.map(l => `[${l.type}] ${l.text}`).join('\n'), 'utf8');
  fs.writeFileSync(path.join(outDir, 'pageerrors.txt'),
    pageErrors.map(e => `[${e.text}] ${e.desc}`).join('\n'), 'utf8');
  fs.writeFileSync(path.join(outDir, 'network.json'), JSON.stringify(netLog, null, 1), 'utf8');
  fs.writeFileSync(path.join(outDir, 'server-stats.json'), JSON.stringify({
    ssoLogin: stats.ssoLogin, fgReq: stats.fgReq, fgHb: stats.fgHb,
    served: stats.served, blockedCount: stats.blocked.length,
    blockedSample: stats.blocked.slice(0, 20),
  }, null, 1), 'utf8');

  // window diff
  if (fps.length && fps[0].__windowDiff) {
    fs.writeFileSync(path.join(outDir, 'window-diff.json'),
      JSON.stringify({ keys: fps[0].__windowDiff, count: fps[0].__windowDiff.length }, null, 1), 'utf8');
  }

  // 9. 指纹一致性判定
  let fpStable = true;
  if (fps.length > 1) {
    const first = JSON.stringify(fps[0].__toStringHashes || {});
    for (let i = 1; i < fps.length; i++) {
      if (JSON.stringify(fps[i].__toStringHashes || {}) !== first) { fpStable = false; break; }
    }
  }

  // 10. 堆增长判定
  let heapGrow = null;
  if (heapAt[1] && heapAt[10]) heapGrow = (heapAt[10] / heapAt[1]);

  const summary = {
    mode: MODE, domain: DOMAIN, minutes: DURATION_MIN,
    fingerprintStable: fpStable,
    outboundBlocked: stats.blocked.length,
    externalRequests: netLog.filter(n => n.blocked).length,
    ssoLogin: stats.ssoLogin, fgReq: stats.fgReq, fgHb: stats.fgHb,
    served: stats.served,
    scenes: states.map(s => s.scene),
    finalScene: states.length ? states[states.length - 1].scene : null,
    heapGrowth: heapGrow,
    pageErrors: pageErrors.length,
    consoleErrors: consoleLines.length,
    shots: shots.map(s => s.file),
  };
  fs.writeFileSync(path.join(WORK, `summary-${MODE}-${DOMAIN}.json`),
                   JSON.stringify(summary, null, 1), 'utf8');

  log('\n=== 汇总 ===');
  log(JSON.stringify(summary, null, 1));

  cdp.close();
  try { edgeProc.kill(); } catch (e) {}
  server.close();
}

main().catch(e => { console.error('FATAL', e); process.exit(1); });
