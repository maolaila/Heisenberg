const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

const orig = fs.readFileSync(ORIG, 'utf8');
const v7 = fs.readFileSync(V7, 'utf8');

// 找 s1k 相关片段
for (const [name, txt] of [['ORIG', orig], ['V7', v7]]) {
  const i = txt.indexOf('s1k');
  console.log(`\n===== ${name}  s1k 出现次数 ${txt.split('s1k').length - 1}`);
  console.log(`首处位置 ${i}`);
  if (i >= 0) console.log(JSON.stringify(txt.slice(Math.max(0,i-300), i+700)));
}

// 也看 U3 函数
for (const [name, txt] of [['ORIG', orig], ['V7', v7]]) {
  const i = txt.indexOf('function U3');
  console.log(`\n===== ${name}  function U3 pos=${i}`);
  if (i >= 0) console.log(JSON.stringify(txt.slice(i, i+600)));
}
