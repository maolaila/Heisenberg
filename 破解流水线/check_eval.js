const fs = require('fs');

const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const UN = 'D:\\gh-deliver\\bis_unflag\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['ORIG', ORIG], ['UNFLAG', UN]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}  len=${t.length}`);
  console.log('  开头 120: ' + JSON.stringify(t.slice(0, 120)));
  console.log('  结尾 200: ' + JSON.stringify(t.slice(-200)));

  // eval( 出现次数
  console.log(`  "eval(" 次数: ${(t.match(/\beval\s*\(/g) || []).length}`);

  // 找最外层 eval 的开始和它的参数起点
  const i = t.indexOf('eval(');
  if (i >= 0) {
    console.log(`  首个 eval( @${i}`);
    console.log(`    eval 后 200 字符: ${JSON.stringify(t.slice(i, i + 200))}`);
  }
}
