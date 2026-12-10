/**
 * apcalls.js: 把 a_p / s9J 的调用点全部还原成可读形式，看清它在替换什么。
 *
 * s9J(目标, 名字, 参数数, 期望值, 标志)
 *   -> a_p(m6J[0][0], 目标, 名字, 参数数, 期望值, 标志)
 */
const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 变量名 -> 值的映射（找 var X = Y / X = Y 的简单赋值）
const varMap = new Map();
const re = /\b([A-Za-z_$][\w$]{1,5})\s*=\s*([A-Za-z_$][\w$]{1,5})\s*;/g;
let m;
while ((m = re.exec(src))) {
  if (!varMap.has(m[1])) varMap.set(m[1], m[2]);
}

// 看这些变量指向什么
const known = new Map();
for (const [k, v] of varMap) {
  if (!known.has(k)) known.set(k, v);
}

// 直接在 s9J 调用里，第一个参数是对象引用；查它的定义
console.log('=== s9J 调用的第一个参数（对方对象）指向谁');
const re2 = /s9J\s*\(\s*([A-Za-z_$][\w$]*)\s*,\s*(?:"([^"]*)"|([A-Za-z_$][\w$]*))\s*,\s*(\d+)\s*,\s*([^,]+),\s*(\d+)\s*\)/g;
const rows = [];
while ((m = re2.exec(src))) {
  rows.push({ obj: m[1], name: m[2] || m[3], argc: m[4], expect: m[5].trim(), flag: m[6] });
}
console.log(`  共 ${rows.length} 处`);

// 找 obj 的定义
const defs = new Map();
for (const r of rows) {
  if (defs.has(r.obj)) continue;
  defs.set(r.obj, null);
}

const re3 = /\b([A-Za-z_$][\w$]{1,5})\s*=\s*(?:([A-Za-z_$][\w$]{1,5})|(L6hQW\[[^\]]+\])\s*\(\s*\)\s*\()/g;
const assign = new Map();
while ((m = re3.exec(src))) assign.set(m[1], m[2] || m[3]);

console.log('\n=== 每个目标对象指向的全局名');
const seenObj = new Set();
for (const r of rows) {
  if (seenObj.has(r.obj)) continue;
  seenObj.add(r.obj);
  const a = assign.get(r.obj);
  console.log(`  ${r.obj.padEnd(6)} -> ${a || '(未知)'}`);
}

console.log('\n=== 调用清单（去重后前 40 条）');
const uniq = new Set();
let shown = 0;
for (const r of rows) {
  const key = r.obj + '|' + r.name;
  if (uniq.has(key)) continue;
  uniq.add(key);
  console.log(`  ${r.obj.padEnd(5)}.${String(r.name).padEnd(22)} argc=${r.argc} expect=${r.expect.padEnd(14)} flag=${r.flag}`);
  if (++shown >= 40) break;
}
console.log(`\n  唯一条目 ${uniq.size} 条`);

// flag 分布
const flags = new Map();
for (const r of rows) flags.set(r.flag, (flags.get(r.flag) || 0) + 1);
console.log(`  flag 分布: ${JSON.stringify([...flags])}`);
