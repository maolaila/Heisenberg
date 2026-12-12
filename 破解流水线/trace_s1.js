const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const KM = JSON.parse(fs.readFileSync(path.join(W, 'tools', 'apkeys.json'), 'utf8'));
const src = fs.readFileSync(path.join(W, 'original/app/assets/main/index.83574.js'), 'utf8');

// s1 是短键，proto=0。它在源码里怎么被赋值的？
console.log('=== 找 "s1" 作为标识符的出现');
let i = 0, n = 0;
while ((i = src.indexOf('s1', i)) >= 0 && n < 12) {
  const b = src[i-1] || ' ', a = src[i+2] || ' ';
  if (!/[\w$]/.test(b) && !/[\w$]/.test(a)) {
    console.log(`  @${i}: ...${src.slice(Math.max(0,i-90), i+90).replace(/\s+/g,' ')}...`);
    n++;
  }
  i += 2;
}

// 找 L6hQW[s1] = 或 NS[s1]=
console.log('\n=== L6hQW[s1] 相关');
for (const p of ['L6hQW[s1]', 'L6hQW["s1"]', '[s1]=']) {
  console.log(`  ${p}: ${(src.split(p).length-1)}`);
}

// y6=l4 附近，l4 是什么
console.log('\n=== y6=l4 上下文');
const yi = src.indexOf('y6=l4');
if (yi > 0) console.log(JSON.stringify(src.slice(yi - 300, yi + 200)));

// 找 l4 的赋值
console.log('\n=== l4= 赋值');
let j = 0, k = 0;
const re = /l4\s*=\s*([^;,)]{1,30})/g;
let m;
while ((m = re.exec(src)) && k < 8) { console.log(`  ${m[0]}`); k++; }
