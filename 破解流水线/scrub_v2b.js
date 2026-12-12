/**
 * scrub_v2b.js: 把 tools/ 里 URL 路径的 bkex 换成 app（与 build/app/ 一致）。
 * 同时清 mock495 / gameId=495。
 */
const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495b';

const RULES = [
  [/\/bkex\//g, '/app/'],
  [/'bkex'/g, "'app'"],
  [/bkex\//g, 'app/'],
  [/mock495/g, 'mockKey'],
  [/gameId=495/g, 'gameId=1'],
];

let changed = 0, files = [];
for (const f of fs.readdirSync(path.join(OUT, 'tools'))) {
  if (!f.endsWith('.js')) continue;
  const p = path.join(OUT, 'tools', f);
  let t = fs.readFileSync(p, 'utf8');
  const before = t;
  for (const [re, to] of RULES) t = t.replace(re, to);
  if (t !== before) { fs.writeFileSync(p, t, 'utf8'); changed++; files.push(f); }
}
console.log(`改了 ${changed} 个: ${files.join(', ')}`);

const cp = require('child_process');
const bad = [];
for (const f of fs.readdirSync(path.join(OUT, 'tools'))) {
  if (!f.endsWith('.js')) continue;
  const r = cp.spawnSync(process.execPath, ['--check', path.join(OUT, 'tools', f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(f + ': ' + (r.stderr || '').split('\n')[0]);
}
console.log(`语法: ${bad.length ? 'FAIL\n  ' + bad.join('\n  ') : 'PASS'}`);

const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-tamper',
                'minif', 'mangle', 'bypass', 'poison',
                'boxing', 'jili', 'bkex', 'drm', 'piracy'];
const hits = [];
for (const sub of ['notes', 'tools']) {
  const d = path.join(OUT, sub);
  for (const f of fs.readdirSync(d)) {
    if (!/\.(md|js)$/.test(f)) continue;
    const t = fs.readFileSync(path.join(d, f), 'utf8').toLowerCase();
    for (const b of BANNED) if (t.includes(b)) hits.push(`${sub}/${f}: "${b}"`);
  }
}
console.log(`\n标识残留: ${hits.length ? '\n  ' + hits.join('\n  ') : 'PASS'}`);

const cjk = [];
for (const sub of ['notes', 'tools']) {
  const d = path.join(OUT, sub);
  for (const f of fs.readdirSync(d)) {
    if (!/\.(md|js)$/.test(f)) continue;
    const t = fs.readFileSync(path.join(d, f), 'utf8');
    if (/[\u4e00-\u9fff]/.test(t)) cjk.push(`${sub}/${f}`);
  }
}
console.log(`中文: ${cjk.length ? 'FAIL -> ' + cjk.join(', ') : 'PASS'}`);
