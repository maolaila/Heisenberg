const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// X9 的赋值
console.log('=== 找 X9 / "X9" 相关');
for (const pat of ['"X9"', "'X9'", 'L6hQW["X9"]', 'L6hQW.X9']) {
  const n = src.split(pat).length - 1;
  if (n) console.log(`  ${pat}: ${n} 次`);
}

// 用 z6 = H4 + k7 构造 X9 的地方
let pos = 0, k = 0;
while ((pos = src.indexOf('z6', pos)) >= 0 && k < 10) {
  const b = src[pos-1] || ' ', a = src[pos+2] || ' ';
  if (!/[\w$]/.test(b) && !/[\w$]/.test(a)) {
    const ctx = src.slice(Math.max(0, pos - 130), pos + 130).replace(/\s+/g, ' ');
    console.log(`\n  z6 @${pos}: ...${ctx}...`);
    k++;
  }
  pos += 2;
}

// x6 和 H6p7AnO
console.log('\n=== x6 / H6p7AnO');
for (const v of ['x6', 'H6p7AnO']) {
  const re = new RegExp(`\\b${v}\\s*=\\s*([^;]{1,80});`, 'g');
  const hits = [...src.matchAll(re)].slice(0, 5).map(x => x[1].trim());
  console.log(`  ${v} = ${JSON.stringify(hits)}`);
}

// L6hQW[522635] 的 H6p7AnO 赋值处
const i = src.indexOf('H6p7AnO');
if (i >= 0) {
  console.log(`\n  H6p7AnO 首现 @${i}: ${JSON.stringify(src.slice(Math.max(0,i-250), i+150))}`);
}
