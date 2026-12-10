const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

// U3 完整代码 + 它的 caller 链
for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}`);

  // U3 定义
  const ui = t.indexOf('function U3');
  let i = t.indexOf('{', ui); let depth = 0, end = -1;
  for (let j = i; j < t.length; j++) {
    if (t[j] === '{') depth++;
    else if (t[j] === '}') { depth--; if (depth === 0) { end = j; break; } }
  }
  console.log('U3 定义:');
  console.log(t.slice(ui, end + 1).replace(/\n\s*/g, ' ').slice(0, 900));

  // L$ 在 y9 里的赋值: L$=L2[C8]
  console.log('\nL$=L2[C8] 上下文:');
  const li = t.indexOf('L$');
  let pos = 0, found = false;
  while ((pos = t.indexOf('L$', pos)) >= 0) {
    const seg = t.slice(Math.max(0,pos-120), pos+180).replace(/\n\s*/g,' ');
    if (seg.includes('L2[') || seg.includes('L$=') || seg.includes('L$ =')) {
      console.log('  ' + seg);
      found = true;
      break;
    }
    pos += 2;
  }
  if (!found) console.log('  (未找到 L2[ 形式)');
}
