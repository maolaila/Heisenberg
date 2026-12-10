const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  // 找 z_ 的赋值
  const re = /z_\s*=\s*[^;]{0,80}/g;
  let m, cnt = 0;
  const hits = [];
  while ((m = re.exec(t)) && cnt < 12) { hits.push(m[0]); cnt++; }
  console.log('z_ 赋值:', JSON.stringify(hits, null, 1));

  // 找 z_ 作为参数
  const i = t.indexOf('z_');
  console.log('z_ 首次出现:', JSON.stringify(t.slice(Math.max(0,i-200), i+150)));

  // L$ 定义
  const j = t.indexOf('L$=');
  console.log('L$= 首处:', JSON.stringify(t.slice(Math.max(0,j-120), j+180)));
}
