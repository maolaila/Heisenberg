const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const D = 'D:\\gh-deliver\\bis_D_u3b\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['D', D]]) {
  const src = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  const i = src.indexOf('H6p7AnO');
  if (i < 0) { console.log('  未找到 H6p7AnO'); continue; }
  console.log(`  H6p7AnO @${i}`);
  const seg = src.slice(Math.max(0, i - 800), i + 60);
  console.log('  ' + seg.replace(/\s+/g, ' ').slice(-780));
}
