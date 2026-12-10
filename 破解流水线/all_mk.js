const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  // 所有 m$k 出现位置
  let pos = 0, k = 0;
  while ((pos = t.indexOf('m$k', pos)) >= 0 && k < 12) {
    const seg = t.slice(Math.max(0,pos-90), pos+70).replace(/\n\s*/g,' ');
    console.log(`  @${pos}: ...${seg}...`);
    pos += 3; k++;
  }
}
