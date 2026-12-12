const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const KM = JSON.parse(fs.readFileSync(path.join(W, 'tools', 'apkeys.json'), 'utf8'));
const keys = Object.keys(KM);

console.log(`apkeys 键数: ${keys.length}`);
console.log(`含 "s1" ? ${keys.includes('s1')}`);
console.log(`"s1" 的值: ${KM['s1']}`);

// 看 self-check 那段代码
const src = fs.readFileSync(path.join(W, 'out/r55/app/assets/main/index.83574.js'), 'utf8');
const col = 12212;
console.log('\n=== 12212 附近');
console.log(JSON.stringify(src.slice(col - 400, col + 300)));

// y6 赋值
const y6 = [];
const re = /\by6\s*=\s*([^;,)]{1,40})/g;
let m;
while ((m = re.exec(src)) && y6.length < 6) y6.push(m[0]);
console.log('\ny6 赋值:', y6);

// L6hQW[s1] 出现
console.log('\nL6hQW[s1] 出现:', (src.match(/L6hQW\[s1\]/g) || []).length);

// 我的 bridge 装的是哪些键（前 10 + 是否含 s1）
const bi = src.indexOf('function install(k)');
if (bi > 0) {
  console.log('\nbridge 段:');
  console.log(src.slice(bi, bi + 200));
}
