const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

const orig = fs.readFileSync(ORIG, 'utf8');
const v7 = fs.readFileSync(V7, 'utf8');

// U3 的 caller：L$(U3, z_) —— 找 L$ 的定义处（y9 内部 case 31）
// 我们要找 "L$=" 在 y9 中的赋值，即 L$=L2[C8]
// 关键：z_ = m$k 在哪里，m$k 是什么

for (const [name, t] of [['ORIG', orig], ['V7', v7]]) {
  console.log(`\n########## ${name}`);
  const i = t.indexOf('z_=');
  if (i < 0) { console.log('  未找到 z_='); continue; }
  console.log('  z_= 上下文:');
  console.log('  ' + JSON.stringify(t.slice(Math.max(0,i-400), i+120)));
}
