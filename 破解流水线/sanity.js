/**
 * sanity.js: 先验证 harness 本身（用最简页面），再验证游戏页面。
 * 若最简页面 evaluate 正常 → harness 没问题，问题在游戏代码。
 * Usage: node sanity.js <port> <cdpPort>
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const { spawn } = require('child_process');
const WebSocket = require('ws');

const PORT = parseInt(process.argv[2] || '18920', 10);
const CDP_PORT = parseInt(process.argv[3] || '19420', 10);
const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));
const log = (...a) => console.log(...a);

const TEST_HTML = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>t</title></head>
<body><canvas id="c" width="640" height="480"></canvas>
<script>
window.__raf = 0;
(function(){var o=requestAnimationFrame;
 requestAnimationFrame=function(cb){window.__raf++;return o.call(window,cb);};})();
function tick(){ requestAnimationFrame(tick); }
tick();
window.__heavy = null;
</script></body></html>`;

const server = http.createServer((req, res) => {
  if (req.url.startsWith('/heavy')) {
    // 模拟死循环页面
    res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'});
    res.end(`<!DOCTYPE html><html><body><script>
      window.__raf=0; var i=0;
      requestAnimationFrame(function loop(){ window.__raf++; requestAnimationFrame(loop); });
      setTimeout(function(){ var s=Date.now(); while(Date.now()-s < 8000){} }, 100);
    </script></body></html>`);
    return;
  }
  res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'});
  res.end(TEST_HTML);
});

const getJson = (u) => new Promise((res,rej)=>http.get(u,r=>{let d='';r.on('data',c=>d+=c);
  r.on('end',()=>{try{res(JSON.parse(d))}catch(e){rej(e)}})}).on('error',rej));
const putJson = (u) => new Promise((res,rej)=>{const q=http.request(u,{method:'PUT'},r=>{
  let d='';r.on('data',c=>d+=c);r.on('end',()=>{try{res(JSON.parse(d))}catch(e){res({})}})});
  q.on('error',rej);q.end();});

class CDP {
  constructor(wsUrl) { this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); this.events = []; }
  async connect() {
    this.ws = new WebSocket(this.wsUrl, { perMessageDeflate: false, maxPayload: 64*1024*1024 });
    await new Promise((res, rej) => { this.ws.once('open', res); this.ws.once('error', rej); });
    this.ws.on('message', (data) => {
      let m; try { m = JSON.parse(data.toString()); } catch (e) { return; }
      if (m.id && this.pending.has(m.id)) { this.pending.get(m.id)(m); this.pending.delete(m.id); }
      else if (m.method) this.events.push(m);
    });
  }
  call(method, params, timeoutMs) {
    const id = ++this.id;
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        if (this.pending.has(id)) { this.pending.delete(id); resolve({ error: 'timeout' }); }
      }, timeoutMs || 6000);
      this.pending.set(id, (m) => { clearTimeout(timer); resolve(m); });
      try { this.ws.send(JSON.stringify({ id, method, params: params || {} })); }
      catch (e) { clearTimeout(timer); resolve({ error: String(e) }); }
    });
  }
  close() { try { this.ws.close(); } catch (e) {} }
}

async function main() {
  await new Promise(r=>server.listen(PORT,'127.0.0.1',r));
  const ud = path.join(require('os').tmpdir(), 'bxs_san_'+Date.now());
  fs.mkdirSync(ud,{recursive:true});
  const ep = spawn(EDGE,['--headless=new',`--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`,'--no-first-run','--no-default-browser-check','--disable-gpu',
    '--no-sandbox','--window-size=1280,720','about:blank'],{stdio:'ignore'});

  let ver=null;
  for(let i=0;i<40;i++){ await new Promise(r=>setTimeout(r,500));
    try{ ver=await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if(ver) break; }catch(e){} }
  if(!ver){ log('EDGE_FAIL'); process.exit(3); }

  // ---- 测试1：最简页面
  {
    const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
    const cdp = new CDP(tab.webSocketDebuggerUrl);
    await cdp.connect();
    await cdp.call('Runtime.enable');
    await cdp.call('Page.enable');
    await cdp.call('Page.navigate',{url:`http://localhost:${PORT}/`});
    await new Promise(r=>setTimeout(r,3000));
    for (let k=1;k<=3;k++) {
      const r = await cdp.call('Runtime.evaluate',{
        expression:`'href='+location.href+';rs='+document.readyState+';raf='+(window.__raf||0)+';canvas='+!!document.querySelector('canvas')`,
        returnByValue:true},4000);
      log(`  TEST1[${k}] ${r.error ? 'TIMEOUT' : JSON.stringify(r.result.result.value)}`);
      await new Promise(r=>setTimeout(r,1000));
    }
    cdp.close();
  }

  // ---- 测试2：故意死循环页面（8 秒）
  {
    const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
    const cdp = new CDP(tab.webSocketDebuggerUrl);
    await cdp.connect();
    await cdp.call('Runtime.enable');
    await cdp.call('Page.enable');
    await cdp.call('Page.navigate',{url:`http://localhost:${PORT}/heavy`});
    await new Promise(r=>setTimeout(r,1500));
    for (let k=1;k<=6;k++) {
      const r = await cdp.call('Runtime.evaluate',{
        expression:`'rs='+document.readyState+';raf='+(window.__raf||0)`,
        returnByValue:true},3000);
      log(`  TEST2[${k}] t=${k*2}s ${r.error ? 'TIMEOUT(忙)' : JSON.stringify(r.result.result.value)}`);
      await new Promise(r=>setTimeout(r,2000));
    }
    cdp.close();
  }

  try { ep.kill(); } catch(e) {}
  server.close();
  log('SANITY_DONE');
  process.exit(0);
}
main().catch(e=>{console.error(e);process.exit(2);});
