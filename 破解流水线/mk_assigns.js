const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

// m$k 是否只被赋值为 0？还是别处有别的值？
for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);
  // 找所有 "m$k=" 或 "m$k =" 赋值
  const re = /m\$k\s*=\s*([^;,)]{1,40})/g;
  let m, k = 0;
  while ((m = re.exec(t)) && k < 10) {
    const at = m.index;
    const ctx = t.slice(Math.max(0, at - 60), at + 60).replace(/\n\s*/g, ' ');
    console.log(`  赋值 -> "${m[1]}"   ctx: ...${ctx}...`);
    k++;
  }
  if (k === 0) console.log('  (没有 m$k= 赋值)');
}
