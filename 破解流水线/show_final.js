const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';

console.log('=== deliver/REPORT.md');
const rp = path.join(W, 'deliver', 'REPORT.md');
if (fs.existsSync(rp)) console.log(fs.readFileSync(rp, 'utf8'));
else console.log('缺');

console.log('\n=== deliver/manifest.json');
const mp = path.join(W, 'deliver', 'manifest.json');
if (fs.existsSync(mp)) {
  const m = JSON.parse(fs.readFileSync(mp, 'utf8'));
  console.log(JSON.stringify(m, null, 1).slice(0, 2500));
} else console.log('缺');

console.log('\n=== deliver/ 结构');
const dl = path.join(W, 'deliver');
if (fs.existsSync(dl)) {
  (function walk(d, ind) {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name);
      const rel = path.relative(dl, p);
      if (e.isDirectory()) {
        console.log(`${ind}[D] ${rel}`);
        walk(p, ind + '  ');
      } else {
        console.log(`${ind}    ${rel.padEnd(50)} ${fs.statSync(p).size} B`);
      }
    }
  })(dl, '  ');
}

console.log('\n=== notes/SMALL-MODEL.md 是否存在');
const sp = path.join(W, 'notes', 'SMALL-MODEL.md');
console.log(fs.existsSync(sp) ? `有 (${fs.statSync(sp).size} B)` : '缺 —— Part B 可能没做完');
if (fs.existsSync(sp)) {
  const t = fs.readFileSync(sp, 'utf8');
  console.log('\n--- 前 3000 字符 ---');
  console.log(t.slice(0, 3000));
}
