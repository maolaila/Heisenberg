const fs = require('fs');
const src = fs.readFileSync('D:\\bxs495b\\original\\app\\assets\\main\\index.83574.js', 'utf8');

// 找 K4N4Qu1 的定义（它应该按 expect 反查短键）
const i = src.indexOf('function K4N4Qu1');
if (i < 0) { console.log('未找到 K4N4Qu1'); process.exit(0); }
console.log('K4N4Qu1 @', i);
let b = src.indexOf('{', i), d = 0, e = -1;
for (let j = b; j < src.length; j++) {
  if (src[j] === '{') d++;
  else if (src[j] === '}') { d--; if (d === 0) { e = j; break; } }
}
console.log(src.slice(i, Math.min(e + 1, i + 1200)));
