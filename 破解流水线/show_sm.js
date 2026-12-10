const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 提取 L6hQW[522635] 那个 IIFE 的完整状态机
const start = src.indexOf('b_ = 0;');
if (start < 0) { console.log('未找到 b_ = 0'); process.exit(0); }

// 找 "var b_, p0" 开始的函数体
const vstart = src.lastIndexOf('var b_, p0', start);
console.log(`状态机起点 @${vstart}`);

// 从 start 往前找 IIFE 的开头
const iife = src.lastIndexOf('function', vstart);
console.log(`所在函数 @${iife}`);

// 提取到 "}();" 结尾
const endMark = src.indexOf('}();', start);
const body = src.slice(vstart, endMark + 5);
console.log(`body len=${body.length}`);

// 列出所有 case 和 b_ 转移
console.log('\n=== case 与转移');
const re = /case (\d+):([\s\S]*?)(?=case \d+:|$)/g;
let m;
while ((m = re.exec(body))) {
  const id = m[1];
  const txt = m[2];
  const trans = [...txt.matchAll(/b_\s*=\s*([^;]{1,40});/g)].map(x => x[1].trim());
  const ret = /return/.test(txt);
  console.log(`  case ${id.padStart(3)} -> ${JSON.stringify(trans)}${ret ? ' [RETURN]' : ''}`);
}
