const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';

// 1. 找 r37 的主文件
const candidates = [
  'out/r37/app/assets/main/index.83574.js',
  'deliver/build/app/assets/main/index.83574.js',
  'out/r37/bkex/assets/main/index.83574.js',
];
let target = null;
for (const c of candidates) {
  const p = path.join(W, c);
  if (fs.existsSync(p)) { target = p; break; }
}
if (!target) { console.log('找不到 r37 主文件'); process.exit(1); }
console.log('r37 main:', target, fs.statSync(target).size, 'B');

const src = fs.readFileSync(target, 'utf8');

// 2. 54950 附近（1-based col）
const col = 54950;
console.log('\n=== 第 54950 列附近');
console.log(JSON.stringify(src.slice(col - 300, col + 200)));

// 3. 找 L6()[ 的模式，看槽位 40 附近
console.log('\n=== L6()[\u0034\u0030] 出现');
const idx40 = [];
let i = 0;
while ((i = src.indexOf('L6()[40]', i)) >= 0 && idx40.length < 5) { idx40.push(i); i += 8; }
console.log('  位置:', idx40);

// 4. 找 p0 的写入点（毒化的可能位置）
console.log('\n=== p0[...] = 的写入点（前 20）');
const w = [];
const re = /p0\[[^\]]{1,20}\]\s*=\s*[^;,)]{1,30}/g;
let m, n = 0;
while ((m = re.exec(src)) && n < 20) {
  w.push({ at: m.index, code: m[0] });
  n++;
}
for (const x of w) console.log(`  @${x.at}  ${x.code.slice(0, 60)}`);

// 5. f3 出现
console.log('\n=== f3 出现次数:', (src.match(/\bf3\b/g) || []).length);
const f3s = [];
i = 0;
while ((i = src.indexOf('f3', i)) >= 0 && f3s.length < 8) { f3s.push(i); i += 2; }
console.log('  位置:', f3s);
