const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// L6hQW 的属性 "X9" 和 "get" 有没有被赋值？
for (const name of ['X9', 'get', 'X9', 'm', 'g9', 't9']) {
  const pats = [
    `L6hQW["${name}"]=`, `L6hQW["${name}"] =`,
    `L6hQW.${name}=`, `L6hQW.${name} =`,
    `L6hQW['${name}']=`, `L6hQW['${name}'] =`,
  ];
  let hits = 0;
  for (const p of pats) hits += src.split(p).length - 1;
  if (hits) console.log(`L6hQW.${name} 赋值 ${hits} 处`);
}

console.log('\n=== 找 X9 的所有出现');
let pos = 0, k = 0;
while ((pos = src.indexOf('X9', pos)) >= 0 && k < 10) {
  const b = src[pos-1] || ' ', a = src[pos+2] || ' ';
  if (!/[\w$]/.test(b) && !/[\w$]/.test(a)) {
    console.log(`  @${pos}: ...${src.slice(Math.max(0,pos-100), pos+100).replace(/\s+/g,' ')}...`);
    k++;
  }
  pos += 2;
}

console.log('\n=== 找 get 的所有出现（字符串形式）');
for (const q of ['"get"', "'get'"]) {
  console.log(`  ${q}: ${src.split(q).length-1} 次`);
}
pos = 0; k = 0;
const re = /["']get["']/g;
let m;
while ((m = re.exec(src)) && k < 6) {
  console.log(`  @${m.index}: ...${src.slice(Math.max(0,m.index-100), m.index+120).replace(/\s+/g,' ')}...`);
  k++;
}
