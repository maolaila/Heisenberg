const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';
const B = 'D:\\gh-deliver\\bis_B_no_interval\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['V7', V7], ['B', B]]) {
  const t = fs.readFileSync(p, 'utf8');
  const idx = t.indexOf('L6hQW[201298]');
  // 找 "case 5:" 之后到 "case 3:" 之间
  const seg = t.slice(idx, idx + 1200);
  const m = seg.match(/case 5:[\s\S]{0,200}/);
  console.log(`\n===== ${name}`);
  console.log(`  case 5 段: ${JSON.stringify((m ? m[0] : 'NOT FOUND').slice(0, 180))}`);
  // F$ 的所有赋值
  const fs_ = [...seg.matchAll(/F\$\s*=\s*([^;]{1,30})/g)].map(x => x[1].trim());
  console.log(`  F$ 赋值: ${JSON.stringify(fs_)}`);
  // 是否有 case 3
  console.log(`  含 "case 3": ${seg.includes('case 3')}`);
  console.log(`  含 "globalThis": ${seg.includes('globalThis')}`);
}
