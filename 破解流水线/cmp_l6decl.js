const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const B = 'D:\\gh-deliver\\bis_unflag\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['UNFLAG', B]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);

  // L6hQW 的声明
  const re = /(?:var\s+)?L6hQW\s*=\s*[^;]{1,60};/g;
  let m, k = 0;
  while ((m = re.exec(t)) && k < 4) {
    console.log(`  声明 @${m.index}: ${m[0].slice(0, 80)}`);
    k++;
  }
  if (!k) console.log('  未找到 L6hQW = ... 的声明');

  // 第一个出现
  const i = t.indexOf('L6hQW');
  console.log(`  首现 @${i}: ${JSON.stringify(t.slice(i, i + 100))}`);

  // s1 / S1 的出现
  for (const v of ['s1', 'S1']) {
    const re2 = new RegExp(`\\b${v}\\b`, 'g');
    console.log(`  "${v}" 出现 ${(t.match(re2) || []).length} 次`);
  }
}
