const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const UN = 'D:\\gh-deliver\\bis_unflag\\files\\bkex\\assets\\main\\index.83574.js';

// 关键：原版里 "s1" 这个键有没有被赋值？怎么赋的？
for (const [name, p] of [['ORIG', ORIG], ['UNFLAG', UN]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);

  // 找 y6 的构造（原版是压缩的）
  for (const pat of ['y6=l4', 'y6 = l4', 'L6hQW[y6]()', 'L6hQW[y6]()(']) {
    const n = t.split(pat).length - 1;
    if (n) console.log(`  "${pat}": ${n} 次`);
  }

  // 找 s1 是怎么成为 L6hQW 的键的
  // 原版写法可能是 L6hQW[<变量>]=... 其中变量最终等于 "s1"
  // 直接搜 "s1" 这个字符串字面量
  for (const pat of ['"s1"', "'s1'", '+= k7', 's1']) {
    const n = t.split(pat).length - 1;
    console.log(`  "${pat}": ${n} 次`);
  }

  // l4 和 V6 的赋值
  for (const v of ['l4', 'V6']) {
    const re = new RegExp(`\\b${v}\\s*=\\s*([^;,)]{1,30})`, 'g');
    const hits = [...t.matchAll(re)].slice(0, 4).map(x => x[1].trim());
    console.log(`  ${v}= : ${JSON.stringify(hits)}`);
  }
}
