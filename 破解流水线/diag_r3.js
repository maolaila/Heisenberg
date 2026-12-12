const fs = require('fs');
const path = require('path');

const p = 'D:\\bxs495\\code\\render3.js';
const t = fs.readFileSync(p, 'utf8');

console.log('=== WORK / FILES_DIR / manFiles 相关行');
const lines = t.split('\n');
for (let i = 0; i < lines.length; i++) {
  const L = lines[i];
  if (/const WORK|const FILES_DIR|const useTreated|const manFiles|manifest\]/.test(L)) {
    console.log(`  ${String(i+1).padStart(3)}: ${L.trim().slice(0, 110)}`);
  }
}

console.log('\n=== manFiles 定义后的 25 行');
const idx = t.indexOf('const manFiles = new Map();');
if (idx >= 0) {
  const seg = t.slice(idx, idx + 1400);
  console.log(seg.split('\n').map((l, i) => `  ${String(i+1).padStart(2)}: ${l.slice(0,110)}`).join('\n'));
} else {
  console.log('  未找到');
}

console.log('\n=== 实际目录检查');
for (const d of ['D:\\bxs495\\processed', 'D:\\bxs495\\processed\\manifest.json']) {
  console.log(`  ${fs.existsSync(d) ? 'OK  ' : 'MISS'} ${d}`);
}
