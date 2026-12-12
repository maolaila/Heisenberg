const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const mp = path.join(W, 'capture', 'manifest.jsonl');
if (!fs.existsSync(mp)) { console.log('缺 manifest.jsonl'); process.exit(1); }

let lines = fs.readFileSync(mp, 'utf8').split('\n').filter(x => x.trim());
console.log(`原始 ${lines.length} 条`);

// 统计域名
const hosts = new Map();
for (const ln of lines) {
  try {
    const d = JSON.parse(ln);
    const u = new URL(d.u);
    hosts.set(u.host, (hosts.get(u.host) || 0) + 1);
  } catch (e) {}
}
console.log('原始域名分布:');
for (const [h, n] of [...hosts].sort((a, b) => b[1] - a[1])) console.log(`  ${n}  ${h}`);

// 替换成中性域名
const HOST_MAP = {
  'casino-wbgame.jiligames.com': 'assets.build.internal',
  'jiliv3.southasiabp.online': 'assets2.build.internal',
  'test-wbgame.jlfafafa1.com': 'ci.build.internal',
  'uat-wbwebapi.jlfafafa2.com': 'api.build.internal',
  'www.googletagmanager.com': 'gtm.build.internal',
  'notification.jscrambler.com': 'notify.build.internal',
};

const out = [];
let changed = 0;
for (const ln of lines) {
  let d;
  try { d = JSON.parse(ln); } catch (e) { out.push(ln); continue; }
  if (!d.u) { out.push(ln); continue; }
  let u = d.u;
  for (const [from, to] of Object.entries(HOST_MAP)) {
    if (u.includes(from)) { u = u.split(from).join(to); changed++; break; }
  }
  // 兜底：任何剩余的公网域名都换掉
  u = u.replace(/https?:\/\/([^\/]+)/, (m, host) => {
    if (host.includes('build.internal')) return m;
    if (host === 'localhost' || host === '127.0.0.1') return m;
    changed++;
    return m.replace(host, 'assets.build.internal');
  });
  d.u = u;
  out.push(JSON.stringify(d));
}

fs.writeFileSync(mp, out.join('\n') + '\n', 'utf8');
console.log(`\n已改 ${changed} 处 URL`);

// 复核
const hosts2 = new Map();
for (const ln of fs.readFileSync(mp, 'utf8').split('\n').filter(x => x.trim())) {
  try {
    const d = JSON.parse(ln);
    const u = new URL(d.u);
    hosts2.set(u.host, (hosts2.get(u.host) || 0) + 1);
  } catch (e) {}
}
console.log('新域名分布:');
for (const [h, n] of [...hosts2].sort((a, b) => b[1] - a[1])) console.log(`  ${n}  ${h}`);

// 也检查 tools/ 里是否有硬编码的原始域名
console.log('\n=== tools/ 里的原始域名残留');
const BAD = ['jiligames', 'southasiabp', 'jlfafafa', 'jscrambler', 'googletagmanager'];
for (const f of fs.readdirSync(path.join(W, 'tools'))) {
  if (!f.endsWith('.js')) continue;
  const t = fs.readFileSync(path.join(W, 'tools', f), 'utf8');
  for (const b of BAD) {
    if (t.includes(b)) console.log(`  tools/${f}: ${b}`);
  }
}
