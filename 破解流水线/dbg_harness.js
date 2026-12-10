/**
 * harness 调试版：只做"加载 → 看 console → 截图"，不跑长跑。
 * 目的是先确认页面能不能起来。
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const url = require('url');
const crypto = require('crypto');
const { spawn } = require('child_process');

const GID = 495;
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';
const MANIFEST = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));
const PORT = 18702;
const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));
const log = (...a) => console.log(...a);

// ---------- 索引
function buildIndex() {
  const idx = new Map();
  const manFiles = new Map(MANIFEST.files.map(f => [f.path, f]));
  const pages = [];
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
  return { idx, manFiles, pages };
}

const MIME = { '.js':'application/javascript', '.json':'application/json',
  '.html':'text/html', '.css':'text/css', '.png':'image/png', '.jpg':'image/jpeg',
  '.webp':'image/webp', '.mp3':'audio/mpeg', '.ttf':'font/ttf', '.woff':'font/woff',
  '.wasm':'application/wasm', '.bin':'application/octet-stream',
  '.cconb':'application/cconb+json', '.plist':'text/xml', '.zip':'application/zip',
  '.astc':'application/octet-stream', '.txt':'text/plain' };

const seen = [];

function makeServer(idx, manFiles) {
  return http.createServer((req, res) => {
    const u = url.parse(req.url, true);
    let p = decodeURIComponent(u.pathname).replace(/^\/+/, '');
    seen.push({ m: req.method, u: req.url, t: Date.now() });

    // 假后端
    if (/sso-login\.api$/.test(u.pathname)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        sendJson(res, {code:0,error:0,data:{token:'mock',ssoKey:'mock',accountId:495001,balance:1000000,gameId:495,demo:true}});
      });
      return;
    }
    if (/\/fg\/req$/.test(u.pathname)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        let q={}; try{q=JSON.parse(b);}catch(e){}
        sendJson(res, {code:0,error:0,cmd:q.cmd||q.command||'?',data:{balance:1000000,result:[],win:0,bet:0}});
      });
      return;
    }
    if (/\/fg\/?$/.test(u.pathname)) { res.writeHead(204); res.end(); return; }
    if (/PlusTrial|LoginTrial/.test(u.pathname)) {
      res.writeHead(302, {Location:`/fg/?gameId=${GID}&demo=true`}); res.end(); return;
    }

    // 静态
    if (p === '') p = 'index.html';
    const hit = idx.get(p);
    if (hit) {
      const mf = manFiles.get(p);
      const local = mf ? path.join(WORK, 'files', p) : hit.obj;
      const f = fs.existsSync(local) ? local : hit.obj;
      const ext = path.extname(f).toLowerCase();
      res.writeHead(200, {'Content-Type': MIME[ext]||'application/octet-stream',
                          'Access-Control-Allow-Origin':'*'});
      res.end(fs.readFileSync(f));
      return;
    }
    if (p === 'index.html') {
      const page = path.join(BASE, 'games', String(GID), 'page.html');
      if (fs.existsSync(page)) {
        res.writeHead(200, {'Content-Type':'text/html'});
        res.end(fs.readFileSync(page));
        return;
      }
    }
    log(`  [404] ${p}`);
    res.writeHead(404); res.end('nf');
  });
}

function sendJson(res, o) {
  const b = JSON.stringify(o);
  res.writeHead(200, {'Content-Type':'application/json; charset=utf-8',
                      'Access-Control-Allow-Origin':'*',
                      'Content-Length': Buffer.byteLength(b)});
  res.end(b);
}

// ---------- CDP
function cdpConnector(wsUrl) {
  const net = require('net');
  const u = new URL(wsUrl);
  const st = { sock: null, buf: Buffer.alloc(0), id: 0, events: [], pending: new Map() };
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
      const b1 = st.buf[0], b2 = st.buf[1];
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
  st.call = (method, params) => new Promise((resolve, reject) => {
    const id = ++st.id;
    const data = Buffer.from(JSON.stringify({id, method, params: params||{}}));
    const mask = crypto.randomBytes(4);
    const masked = Buffer.from(data.map((b,i)=>b^mask[i%4]));
    let hdr;
    if (data.length < 126) { hdr = Buffer.from([0x81, 0x80|data.length]); }
    else if (data.length < 65536) { hdr = Buffer.alloc(4); hdr[0]=0x81; hdr[1]=0x80|126; hdr.writeUInt16BE(data.length,2); }
    else { hdr = Buffer.alloc(10); hdr[0]=0x81; hdr[1]=0x80|127; hdr.writeBigUInt64BE(BigInt(data.length),2); }
    st.pending.set(id, resolve);
    st.sock.write(Buffer.concat([hdr, mask, masked]));
    setTimeout(()=>{ if (st.pending.has(id)) { st.pending.delete(id); resolve({error:'timeout'}); } }, 30000);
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
  log('=== harness 调试版');
  const { idx, manFiles } = buildIndex();
  log(`索引 ${idx.size}`);
  const server = makeServer(idx, manFiles);
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));
  log(`服务器 :${PORT}`);

  const cdpPort = 19210;
  const ud = path.join(require('os').tmpdir(), 'bxs_dbg_' + Date.now());
  fs.mkdirSync(ud, {recursive:true});
  const ep = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${cdpPort}`,
    `--user-data-dir=${ud}`, '--no-first-run', '--no-default-browser-check',
    '--disable-gpu', '--no-sandbox', 'about:blank'], {stdio:'ignore'});

  let ver = null;
  for (let i=0;i<40;i++) { await new Promise(r=>setTimeout(r,500));
    try { ver = await getJson(`http://127.0.0.1:${cdpPort}/json/version`); if (ver) break; } catch(e){} }
  if (!ver) { log('Edge 失败'); process.exit(1); }
  log(`Edge ${ver.Browser}`);

  const tab = await putJson(`http://127.0.0.1:${cdpPort}/json/new?about:blank`);
  const cdp = cdpConnector(tab.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.call('Runtime.enable');
  await cdp.call('Page.enable');
  await cdp.call('Log.enable');

  log(`导航 http://localhost:${PORT}/`);
  await cdp.call('Page.navigate', {url: `http://localhost:${PORT}/`});
  await new Promise(r => setTimeout(r, 10000));

  // 页面状态
  const st = await cdp.call('Runtime.evaluate', {
    expression: `JSON.stringify({
      url: location.href,
      title: document.title,
      readyState: document.readyState,
      scripts: [...document.scripts].map(s=>s.src||'(inline)').slice(0,10),
      canvas: !!document.querySelector('canvas'),
      hasCC: typeof window.cc,
      hasSystem: typeof window.System,
      bodyLen: document.body ? document.body.innerHTML.length : 0
    })`, returnByValue: true});
  log('\n=== 页面状态');
  try { log(JSON.stringify(JSON.parse(st.result.result.value), null, 1)); }
  catch(e) { log(JSON.stringify(st).slice(0,300)); }

  // console 错误
  const errs = [];
  for (const e of cdp.events) {
    if (e.method === 'Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails||{};
      errs.push('EXC: ' + (d.text||'') + ' ' + (((d.exception||{}).description)||'').slice(0,200));
    } else if (e.method === 'Log.entryAdded' && e.params.entry.level === 'error') {
      errs.push('LOG: ' + (e.params.entry.text||'').slice(0,200));
    } else if (e.method === 'Runtime.consoleAPICalled' && e.params.type === 'error') {
      errs.push('CON: ' + (e.params.args||[]).map(a=>a.value||a.description||'').join(' ').slice(0,200));
    }
  }
  log(`\n=== 错误 ${errs.length} 条`);
  errs.slice(0,15).forEach(e => log('  ' + e));

  // 截图
  const shot = await cdp.call('Page.captureScreenshot', {format:'png'});
  if (shot.result && shot.result.data) {
    const f = path.join(WORK, 'debug-shot.png');
    fs.writeFileSync(f, Buffer.from(shot.result.data, 'base64'));
    log(`\n截图 -> ${f}`);
  }

  // 服务器收到了什么
  log(`\n=== 服务器请求 ${seen.length} 条`);
  seen.slice(0, 20).forEach(s => log(`  ${s.m} ${s.u}`));

  try { ep.kill(); } catch(e) {}
  server.close();
}

main().catch(e => { console.error(e); process.exit(1); });
