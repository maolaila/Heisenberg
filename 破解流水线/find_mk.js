const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}  len=${t.length}`);

  for (const needle of ['z_ = m$k', 'z_=m$k', 'm$k']) {
    const n = t.split(needle).length - 1;
    console.log(`  "${needle}" x${n}`);
  }

  // m$k 作为形参
  const mi = t.search(/m\$k\s*[,)]/);
  console.log(`  m$k 作为形参 pos=${mi}`);
  if (mi > 0) {
    // 往前找 function 或 (
    const seg = t.slice(Math.max(0, mi - 500), mi + 80);
    console.log('  上下文: ' + JSON.stringify(seg.slice(-480)));
  }

  // 找 U3 调用链: L$(U3, z_)
  const ui = t.indexOf('U3');
  console.log(`  U3 首现 pos=${ui}`);
}
