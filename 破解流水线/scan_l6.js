const fs = require('fs');
const path = require('path');

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = 'D:\\gh-deliver\\bis_unflag';
const MAN = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));

console.log('=== 各处理文件里 L6hQW 的出现次数');
for (const f of MAN.files) {
  const p = path.join(WORK, 'files', f.path);
  if (!fs.existsSync(p)) continue;
  const t = fs.readFileSync(p, 'utf8');
  const n = t.split('L6hQW').length - 1;
  console.log(`  ${n.toString().padStart(6)}  ${f.path}`);
}

console.log('\n=== 库里是否已经存在 L6hQW 这个名字（其他文件）');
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

const hits = [];
for (const [rel, obj] of idx) {
  if (!fs.existsSync(obj)) continue;
  if (!/\.js$/.test(rel)) continue;
  if (fs.statSync(obj).size > 30 * 1024 * 1024) continue;
  let t;
  try { t = fs.readFileSync(obj, 'utf8'); } catch (e) { continue; }
  if (!t.includes('L6hQW')) continue;
  const n = t.split('L6hQW').length - 1;
  hits.push({ rel, n });
}
console.log(`  含 L6hQW 的文件 ${hits.length} 个`);
for (const h of hits.sort((a,b)=>b.n-a.n).slice(0, 12)) {
  console.log(`  ${String(h.n).padStart(6)}  ${h.rel}`);
}

// 是否有人 "声明" L6hQW（开头或 = 赋值）
console.log('\n=== 是否有文件里写了 L6hQW = ... 的声明');
for (const h of hits) {
  const obj = idx.get(h.rel);
  if (!fs.existsSync(obj)) continue;
  const t = fs.readFileSync(obj, 'utf8');
  for (const pat of ['var L6hQW', 'let L6hQW', 'const L6hQW', 'window.L6hQW', 'L6hQW =']) {
    if (t.includes(pat)) {
      console.log(`  ${h.rel}: 含 "${pat}"`);
    }
  }
}
