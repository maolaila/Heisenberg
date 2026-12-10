/**
 * 定位 pgw 报错：对比原版与处理后文件第 18 行附近。
 */
const fs = require('fs');
const path = require('path');

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';
const MAN = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));

const target = MAN.files.find(f => f.path.includes('assets/main/index.83574.js'));
console.log('文件:', target.path);
const obj = path.join(BASE, 'objects', target.original_sha256.slice(0,2), target.original_sha256);
const orig = fs.readFileSync(obj, 'utf8');
const fixed = fs.readFileSync(path.join(WORK, 'files', target.path), 'utf8');

console.log(`原版 ${orig.length} chars (${orig.split('\n').length} 行)`);
console.log(`处理 ${fixed.length} chars (${fixed.split('\n').length} 行)`);

console.log('\n=== 处理后的 16-24 行（报错点）');
const fl = fixed.split('\n');
for (let i = 15; i < 26 && i < fl.length; i++) {
  const line = fl[i];
  console.log(`  ${String(i+1).padStart(3)}: ${line.slice(0, 300)}`);
}

console.log('\n=== 处理后文件里 pgw 出现次数:', (fixed.match(/pgw/g)||[]).length);
console.log('=== 原版里 pgw 出现次数:', (orig.match(/pgw/g)||[]).length);

// 原版的 pgw 上下文
const oi = orig.indexOf('pgw');
if (oi >= 0) {
  console.log('\n=== 原版 pgw 上下文');
  console.log(JSON.stringify(orig.slice(Math.max(0,oi-300), oi+200)));
}
const fi = fixed.indexOf('pgw');
if (fi >= 0) {
  console.log('\n=== 处理后 pgw 上下文');
  console.log(JSON.stringify(fixed.slice(Math.max(0,fi-300), fi+200)));
}

// 处理后的前 30 行（看结构被改成了啥样）
console.log('\n=== 处理后前 6 行');
fl.slice(0,6).forEach((l,i)=>console.log(`  ${i+1}: ${l.slice(0,250)}`));

// 原版前 3 行
console.log('\n=== 原版前 3 行');
orig.split('\n').slice(0,3).forEach((l,i)=>console.log(`  ${i+1}: ${l.slice(0,250)}`));
