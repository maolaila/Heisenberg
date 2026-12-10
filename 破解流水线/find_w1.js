const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  // W1= 的赋值（W1 决定 L2[W1]，L2 决定 L$=L2[C8]）
  const re = /W1\s*=[^;]{0,60}/g;
  let m, k = 0;
  const hits = [];
  while ((m = re.exec(t)) && k < 10) { hits.push(m[0].slice(0,60)); k++; }
  console.log('W1=:', JSON.stringify(hits, null, 1));

  // C8=
  const re2 = /C8\s*=[^;]{0,50}/g;
  const h2 = [];
  k = 0;
  while ((m = re2.exec(t)) && k < 8) { h2.push(m[0].slice(0,50)); k++; }
  console.log('C8=:', JSON.stringify(h2, null, 1));
}
