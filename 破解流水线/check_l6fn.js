const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const UN = 'D:\\gh-deliver\\bis_unflag\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['UNFLAG', UN]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);

  for (const pat of ['function L6hQW()', 'function L6hQW (', 'L6hQW = function', 'L6hQW[201298]']) {
    console.log(`  "${pat}": ${t.split(pat.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).length - 1} 次(字面)`);
  }

  // 用正则找 function L6hQW 的形态
  const m = t.match(/function\s+L6hQW\s*\([^)]*\)\s*\{[^}]*\}/);
  console.log(`  function L6hQW 形态: ${m ? JSON.stringify(m[0].slice(0, 80)) : '未找到'}`);

  // 正则找所有 function 声明
  const decls = [...t.matchAll(/function\s+(L6hQW)\s*\(/g)].map(x => x.index);
  console.log(`  function L6hQW( 出现位置: ${JSON.stringify(decls)}`);

  // 201298 的位置
  const i2 = t.indexOf('201298');
  console.log(`  201298 首现 @${i2}`);
  console.log(`    上下文: ${JSON.stringify(t.slice(Math.max(0, i2 - 30), i2 + 60))}`);

  // 关键：文件是否是严格模式？
  console.log(`  "use strict" 出现: ${(t.match(/["']use strict["']/g) || []).length} 次`);
  console.log(`  开头 60 字符: ${JSON.stringify(t.slice(0, 60))}`);
}
