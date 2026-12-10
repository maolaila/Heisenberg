/**
 * harness 调试版 v2
 *   - 页面挂在 /bkex/ 下（原始站点的真实前缀）
 *   - 启用 Fetch 域拦截：非本地请求一律 failRequest，并记录
 *   - 打印 import-map 内容、页面状态、console、截图
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const url = require('url');
const crypto = require('crypto');
const { spawn } = require('child_process');

const GID = 495;
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = process.env.BXS_WORK || 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';
const MANIFEST = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));
const PORT = parseInt(process.env.BXS_PORT || '18703', 10);
const CDP_PORT = 19211;
const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));
const log = (...a) => console.log(...a);

function buildIndex() {
  const idx = new Map();
  const manFiles = new Map(MANIFEST.files.map(f => [f.path, f]));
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

const MIME = { '.js':'application/javascript', '.json':'application/json',
  '.html':'text/html', '.css':'text/css', '.png':'image/png', '.jpg':'image/jpeg',
  '.webp':'image/webp', '.mp3':'audio/mpeg', '.ttf':'font/ttf', '.woff':'font/woff',
  '.wasm':'application/wasm', '.bin':'application/octet-stream',
  '.cconb':'application/cconb+json', '.plist':'text/xml', '.zip':'application/zip',
  '.astc':'application/octet-stream', '.txt':'text/plain', '.mp4':'video/mp4',
  '.svg':'image/svg+xml', '.ico':'image/x-icon' };

const seen = [];
const nf = [];

function sendJson(res, o) {
  const b = JSON.stringify(o);
  res.writeHead(200, {'Content-Type':'application/json; charset=utf-8',
                      'Access-Control-Allow-Origin':'*',
                      'Content-Length': Buffer.byteLength(b)});
  res.end(b);
}

function makeServer(idx, manFiles) {
  return http.createServer((req, res) => {
    const u = url.parse(req.url, true);
    let p = decodeURIComponent(u.pathname).replace(/^\/+/, '');
    seen.push({ m: req.method, u: req.url });

    if (/sso-login\.api$/.test(p)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        sendJson(res, {code:0,error:0,data:{token:'mock',ssoKey:'mock',
          accountId:495001,balance:1000000,gameId:495,demo:true}});
      });
      return;
    }
    if (/\/fg\/req$/.test(p)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        let q={}; try{q=JSON.parse(b);}catch(e){}
        sendJson(res, {code:0,error:0,cmd:q.cmd||q.command||'?',
          data:{balance:1000000,result:[],win:0,bet:0}});
      });
      return;
    }
    if (/^fg\/?$/.test(p)) { res.writeHead(204); res.end(); return; }
    if (/PlusTrial|LoginTrial/.test(p)) {
      res.writeHead(302, {Location:`/bkex/?gameId=${GID}&demo=true`}); res.end(); return;
    }

    // 目录请求 -> page.html
    if (p === '' || p === 'bkex' || p === 'bkex/' || p === 'index.html' || p === 'bkex/index.html') {
      const page = path.join(BASE, 'games', String(GID), 'page.html');
      res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'});
      res.end(fs.readFileSync(page));
      return;
    }

    const hit = idx.get(p);
    if (hit) {
      const mf = manFiles.get(p);
      const local = mf ? path.join(WORK, 'files', p) : hit.obj;
      const f = fs.existsSync(local) ? local : hit.obj;
      const ext = path.extname(f).toLowerCase();
      const data = fs.readFileSync(f);
      res.writeHead(200, {'Content-Type': MIME[ext]||'application/octet-stream',
                          'Access-Control-Allow-Origin':'*',
                          'Content-Length': data.length});
      res.end(data);
      return;
    }
    nf.push(p);
    log(`  [404] ${p}`);
    res.writeHead(404); res.end('nf');
  });
}

function cdpConnector(wsUrl) {
  const net = require('net');
  const u = new URL(wsUrl);
  const st = { sock:null, buf:Buffer.alloc(0), id:0, events:[], pending:new Map() };
  st.connect = () => new Promise((resolve, reject) => {
    const s = net.createConnection({host:u.hostname, port:u.port||80}, () => {
      const key = crypto.randomBytes(16).toString('base64');
      s.write(`GET ${u.pathname}${u.search||''} HTTP/1.1\r\nHost: ${u.host}\r\n` +
              `Upgrade: websocket\r\nConnection: Upgrade\r\n` +
              `Sec-WebSocket-Key: ${key}\r\nSec-WebSocket-Version: 13\r\n\r\n`);
    });
    let acc = Buffer.alloc(0);
    s.on('data', function onHand(d) {
      acc = Buffer.concat([acc, d]);
      const i = acc.indexOf('\r\n\r\n');
      if (i < 0) return;
      const head = acc.slice(0, i).toString();
      s.removeListener('data', onHand);
      if (!head.includes('101')) return reject(new Error(head.slice(0,120)));
      st.buf = acc.slice(i+4);
      st.sock = s;
      s.on('data', x => { st.buf = Buffer.concat([st.buf, x]); st.drain(); });
      st.drain();
      resolve();
    });
    s.on('error', reject);
  });
  st.drain = () => {
    for (;;) {
      if (st.buf.length < 2) return;
      const b2 = st.buf[1];
      let len = b2 & 0x7f, off = 2;
      if (len === 126) { if (st.buf.length < 4) return; len = st.buf.readUInt16BE(2); off = 4; }
      else if (len === 127) { if (st.buf.length < 10) return; len = Number(st.buf.readBigUInt64BE(2)); off = 10; }
      if (st.buf.length < off + len) return;
      const pl = st.buf.slice(off, off+len);
      st.buf = st.buf.slice(off+len);
      try {
        const m = JSON.parse(pl.toString());
        if (m.id && st.pending.has(m.id)) { st.pending.get(m.id)(m); st.pending.delete(m.id); }
        else if (m.method) st.events.push(m);
      } catch(e) {}
    }
  };
  st.call = (method, params) => new Promise((resolve) => {
    const id = ++st.id;
    const data = Buffer.from(JSON.stringify({id, method, params: params||{}}));
    const mask = crypto.randomBytes(4);
    const masked = Buffer.from(data.map((b,i)=>b^mask[i%4]));
    let hdr;
    if (data.length < 126) hdr = Buffer.from([0x81, 0x80|data.length]);
    else if (data.length < 65536) { hdr = Buffer.alloc(4); hdr[0]=0x81; hdr[1]=0x80|126; hdr.writeUInt16BE(data.length,2); }
    else { hdr = Buffer.alloc(10); hdr[0]=0x81; hdr[1]=0x80|127; hdr.writeBigUInt64BE(BigInt(data.length),2); }
    st.pending.set(id, resolve);
    st.sock.write(Buffer.concat([hdr, mask, masked]));
    setTimeout(()=>{ if (st.pending.has(id)) { st.pending.delete(id); resolve({error:'timeout', method}); } }, 30000);
  });
  return st;
}

function getJson(u) {
  return new Promise((res, rej) => http.get(u, r => {
    let d=''; r.on('data',c=>d+=c); r.on('end',()=>{try{res(JSON.parse(d))}catch(e){rej(e)}});
  }).on('error', rej));
}
function putJson(u) {
  return new Promise((res, rej) => {
    const q = http.request(u, {method:'PUT'}, r => {
      let d=''; r.on('data',c=>d+=c); r.on('end',()=>{try{res(JSON.parse(d))}catch(e){res({})}});
    });
    q.on('error', rej); q.end();
  });
}

async function main() {
  log('=== harness 调试 v2（/bkex/ 前缀 + 网络拦截）');
  const { idx, manFiles } = buildIndex();
  log(`索引 ${idx.size}`);

  // 打印 import-map
  for (const k of idx.keys()) {
    if (k.includes('import-map')) {
      log(`import-map ${k}: ${fs.readFileSync(idx.get(k).obj, 'utf8').slice(0, 200)}`);
    }
  }

  const server = makeServer(idx, manFiles);
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));
  log(`服务器 :${PORT}`);

  const ud = path.join(require('os').tmpdir(), 'bxs_dbg2_' + Date.now());
  fs.mkdirSync(ud, {recursive:true});
  const ep = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`, '--no-first-run', '--no-default-browser-check',
    '--disable-gpu', '--no-sandbox', '--disable-extensions',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    'about:blank'], {stdio:'ignore'});

  let ver = null;
  for (let i=0;i<40;i++) { await new Promise(r=>setTimeout(r,500));
    try { ver = await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if (ver) break; } catch(e){} }
  if (!ver) { log('Edge 失败'); process.exit(1); }
  log(`Edge ${ver.Browser}`);

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = cdpConnector(tab.webSocketDebuggerUrl);
  await cdp.connect();
  for (const d of ['Runtime','Page','Log','Network']) {
    const r = await cdp.call(`${d}.enable`);
    log(`  enable ${d}: ${r.error ? 'FAIL ' + r.error.message : 'OK'}`);
  }

  // 网络拦截：只允许本地
  const blocked = [];
  const allowed = [];
  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const allowPrefix = [`http://localhost:${PORT}/`, `http://127.0.0.1:${PORT}/`];
  setInterval(async () => {
    for (;;) {
      const i = cdp.events.findIndex(e => e.method === 'Fetch.requestPaused');
      if (i < 0) break;
      const ev = cdp.events.splice(i, 1)[0];
      const { requestId, request } = ev.params;
      const u = request.url;
      if (allowPrefix.some(p => u.startsWith(p)) || u.startsWith('data:') || u.startsWith('blob:')
          || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        allowed.push(u);
        await cdp.call('Fetch.continueRequest', { requestId });
      } else {
        blocked.push(u);
        await cdp.call('Fetch.failRequest', { requestId, errorReason: 'Aborted' });
      }
    }
  }, 30);

  // 注入计数
  await cdp.call('Page.addScriptToEvaluateOnNewDocument', {
    source: `window.__rafCount=0;
      (function(){const o=window.requestAnimationFrame;
       window.requestAnimationFrame=function(cb){window.__rafCount++;return o.call(window,cb);};})();
      window.__startTs=Date.now();`,
  });

  const target = `http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`;
  log(`导航 ${target}`);
  await cdp.call('Page.navigate', {url: target});
  await new Promise(r => setTimeout(r, 20000));

  const st = await cdp.call('Runtime.evaluate', {
    expression: `JSON.stringify({
      url: location.href, title: document.title, readyState: document.readyState,
      canvas: !!document.querySelector('canvas'),
      canvasSize: (document.querySelector('canvas')||{}).width + 'x' + (document.querySelector('canvas')||{}).height,
      hasCC: typeof window.cc, hasSystem: typeof window.System,
      raf: window.__rafCount||0,
      scene: (window.cc && cc.director && cc.director.getScene) ? (cc.director.getScene()||{}).name : null,
      nodeCount: (window.cc && cc.director && cc.director.getScene) ?
        (function(){try{let n=0;const w=[cc.director.getScene()];while(w.length){const x=w.pop();if(!x)continue;n++;if(x.children)w.push(...x.children);}return n;}catch(e){return -1;}})() : null,
      heap: (performance.memory||{}).usedJSHeapSize
    })`, returnByValue: true});
  log('\n=== 页面状态');
  try { log(JSON.stringify(JSON.parse(st.result.result.value), null, 1)); }
  catch(e) { log(JSON.stringify(st).slice(0,400)); }

  const errs = [];
  for (const e of cdp.events) {
    if (e.method === 'Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails||{};
      errs.push('EXC: ' + (d.text||'') + ' | ' + (((d.exception||{}).description)||'').replace(/\n/g,' ').slice(0,220));
    } else if (e.method === 'Log.entryAdded' && e.params.entry.level === 'error') {
      errs.push('LOG: ' + (e.params.entry.text||'').slice(0,220));
    } else if (e.method === 'Runtime.consoleAPICalled' && e.params.type === 'error') {
      errs.push('CON: ' + (e.params.args||[]).map(a=>a.value||a.description||'').join(' ').replace(/\n/g,' ').slice(0,220));
    }
  }
  log(`\n=== 错误 ${errs.length} 条`);
  errs.slice(0,20).forEach(e => log('  ' + e));

  const shot = await cdp.call('Page.captureScreenshot', {format:'png'});
  if (shot.result && shot.result.data) {
    const f = path.join(WORK, 'debug-shot2.png');
    fs.writeFileSync(f, Buffer.from(shot.result.data, 'base64'));
    log(`\n截图 -> ${f}`);
  }

  log(`\n=== 本地请求 ${allowed.length} 条, 拦截外网 ${blocked.length} 条`);
  blocked.slice(0,10).forEach(u => log(`  BLOCKED ${u.slice(0,110)}`));
  if (nf.length) { log(`=== 404 ${nf.length} 条`); nf.slice(0,15).forEach(p=>log('  '+p)); }
  log(`=== 服务器收到 ${seen.length} 条（前 20）`);
  seen.slice(0,20).forEach(s => log(`  ${s.m} ${s.u}`));

  try { ep.kill(); } catch(e) {}
  server.close();
  process.exit(0);
}

main().catch(e => { console.error(e); process.exit(1); });
