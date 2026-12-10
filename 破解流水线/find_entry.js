const fs = require('fs');
const path = require('path');

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';

// 找 index.05ba3.js（入口）和 application.c996c.js
const idx = new Map();
for (const site of ['full', 'full-heibao', 'client-en']) {
  const mp = path.join(BASE, 'games', '495', site, 'manifest.jsonl');
  if (!fs.existsSync(mp)) continue;
  for (const line of fs.readFileSync(mp, 'utf8').split('\n')) {
    if (!line.trim()) continue;
    let d; try { d = JSON.parse(line); } catch (e) { continue; }
    const m = (d.u || '').match(/^https?:\/\/[^/]+\/(.+)$/);
    if (!m || !d.sha256) continue;
    const rel = m[1].split('?')[0];
    if (idx.has(rel)) continue;
    idx.set(rel, path.join(BASE, 'objects', d.sha256.slice(0, 2), d.sha256));
  }
}

const targets = [...idx.keys()].filter(k =>
  /index\.[0-9a-f]{5}\.js$/.test(k) || /application\.[0-9a-f]+\.js$/.test(k));
console.log('=== 入口/应用文件');
for (const t of targets) console.log('  ' + t);

console.log('\n=== 这些文件里 L6hQW / 全局污染 相关');
for (const t of targets) {
  const obj = idx.get(t);
  if (!obj || !fs.existsSync(obj)) continue;
  const src = fs.readFileSync(obj, 'utf8');
  const has = src.includes('L6hQW');
  console.log(`\n--- ${t}  len=${src.length}  L6hQW=${has}`);

  // 找 "window[" 形式的动态属性写入
  const ww = [...src.matchAll(/window\s*\[[^\]]{1,40}\]\s*=/g)].slice(0, 10).map(x => x[0]);
  if (ww.length) console.log(`  window[...]= : ${JSON.stringify(ww.slice(0,8))}`);

  // 找 eval / Function 构造
  if (/\beval\s*\(/.test(src)) console.log('  含 eval(');
  if (/new\s+Function\s*\(/.test(src)) console.log('  含 new Function(');

  // 前 400 字符
  console.log('  头: ' + JSON.stringify(src.slice(0, 300)));
}
