const fs = require('fs');
const ORIG = 'D:\\gamehub-calc\\vendor-capture\\jili\\objects\\d0\\d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393';
const V7 = 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';

function findReturn(t, from) {
  // 从 from 开始，找匹配的 IIFE 结束，并找所有顶层 return
  const start = t.indexOf('L6hQW[601943]', from);
  // 找到 (function(){ ... })();
  const fnStart = t.indexOf('function', start);
  let i = t.indexOf('{', fnStart);
  let depth = 0, end = -1;
  for (let j = i; j < t.length; j++) {
    const c = t[j];
    if (c === '{') depth++;
    else if (c === '}') { depth--; if (depth === 0) { end = j; break; } }
  }
  return { start, fnStart, bodyStart: i, end, body: t.slice(i, end + 1) };
}

for (const [name, p] of [['ORIG', ORIG], ['V7', V7]]) {
  const t = fs.readFileSync(p, 'utf8');
  const r = findReturn(t, 0);
  console.log(`\n########## ${name}  IIFE body ${r.body.length} chars`);
  // 找 return 语句
  const re = /return\s+[^;]{0,80};/g;
  let m, k = 0;
  while ((m = re.exec(r.body)) && k < 6) {
    console.log(`  ret: ${JSON.stringify(m[0].slice(0,100))}`);
    k++;
  }
  // 尾部 200 字符
  console.log('  body 尾部: ' + JSON.stringify(r.body.slice(-260)));
}
