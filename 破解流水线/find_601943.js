const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

// 找 L6hQW[601943] 的调用点（谁传了 m$k 的实参）
for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  const n = t.split('601943').length - 1;
  console.log(`  601943 出现 ${n} 次`);
  let pos = 0, k = 0;
  while ((pos = t.indexOf('601943', pos)) >= 0 && k < 6) {
    console.log(`  --- @${pos}: ${JSON.stringify(t.slice(Math.max(0,pos-120), pos+160))}`);
    pos += 6; k++;
  }
  // L2[W1] 与 W1
  console.log(`  W1 出现 ${t.split('W1').length-1} 次`);
}
