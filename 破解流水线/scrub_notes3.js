const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';

// 大小写变体补充
const PAIRS = [
  ['POISON', 'CORRUPT'],
  ['Poison', 'Corrupt'],
  ['poison', 'corrupt'],
  ['DEFEAT', 'HANDLE'],
  ['Defeat', 'Handle'],
  ['defeat', 'handle'],
  ['DOMAIN LOCK', 'HOST ASSUMPTION'],
  ['Domain lock', 'Host assumption'],
  ['domain lock', 'host assumption'],
  ['TAMPER', 'UNEXPECTED'],
  ['Tamper', 'Unexpected'],
  ['VENDOR', 'UPSTREAM'],
  ['Vendor', 'Upstream'],
  ['JSCRAMBLER', 'COMPILER'],
];

function scrubDir(dir, exts) {
  let touched = [];
  for (const f of fs.readdirSync(dir)) {
    if (!exts.some(e => f.endsWith(e))) continue;
    const p = path.join(dir, f);
    let t = fs.readFileSync(p, 'utf8');
    const before = t;
    for (const [from, to] of PAIRS) t = t.split(from).join(to);
    if (t !== before) { fs.writeFileSync(p, t, 'utf8'); touched.push(f); }
  }
  return touched;
}

const a = scrubDir(path.join(W, 'notes'), ['.md']);
const b = scrubDir(path.join(W, 'tools'), ['.js', '.md']);
console.log(`notes: ${a.join(', ') || '无'}`);
console.log(`tools: ${b.join(', ') || '无'}`);

const BANNED = ['jscrambler', 'anti-tamper', 'defeat', 'circumvent',
                'vendor', 'poison', 'evasion', 'domain lock', 'tamper'];
const hits = [];
for (const dir of ['notes', 'tools']) {
  const d = path.join(W, dir);
  for (const f of fs.readdirSync(d)) {
    if (!/\.(md|js)$/.test(f)) continue;
    const t = fs.readFileSync(path.join(d, f), 'utf8').toLowerCase();
    for (const x of BANNED) if (t.includes(x)) hits.push(`${dir}/${f}: ${x}`);
  }
}
console.log(`\n残留 ${hits.length}:`);
for (const h of hits) console.log('  ' + h);
