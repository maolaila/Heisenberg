const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const D = 'D:\\gh-deliver\\bis_D_u3b\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['D', D]]) {
  const src = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  const i = src.indexOf('x6 = new (L6hQW[z6])');
  if (i < 0) { console.log('  未找到 x6 构造'); continue; }
  // 往前找 700 字符看状态机
  const seg = src.slice(Math.max(0, i - 700), i + 120);
  console.log(seg.replace(/\s+/g, ' '));
}
