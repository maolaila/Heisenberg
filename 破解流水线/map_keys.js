/**
 * map_keys.js: 从源码建立「短键变量 -> 真实方法名」映射。
 *
 * 原理：apkeys.json 的 key 是短名变量，但源码里对应的 s9J 调用是
 *   s9J(<targetVar>, "<真实方法名>", <argc>, <expect>, <flag>)
 * 而短键在别处由 K4N4Qu1 或 s9J 内部按 <expect> 反查。
 *
 * 更直接：apkeys.json 生成时应该记录了 expect 槽位。
 * 这里从 apkeys.json 的 value（proto 标记）反推不出来，
 * 所以改用：枚举所有 s9J 调用，用 argc 判断 proto，再和第 2 参配对。
 *
 * 输出 keyowner.json: { 短键: 真实方法名或 null }
 */
const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const KM = JSON.parse(fs.readFileSync(W + '\\tools\\apkeys.json', 'utf8'));
const src = fs.readFileSync(W + '\\original\\app\\assets\\main\\index.83574.js', 'utf8');

// 深括号解析所有 s9J 调用，拿全参数
const re = /s9J\s*\(/g;
const calls = [];
let m;
while ((m = re.exec(src))) {
  let j = m.index + m[0].length, depth = 1, args = [], cur = j;
  for (; j < src.length && depth > 0; j++) {
    const c = src[j];
    if (c === '(' || c === '[' || c === '{') depth++;
    else if (c === ')' || c === ']' || c === '}') { depth--; if (!depth) { args.push(src.slice(cur, j)); break; } }
    else if (depth === 1 && c === ',') { args.push(src.slice(cur, j)); cur = j + 1; }
  }
  if (args.length >= 4) calls.push(args.map(a => a.trim()));
}
console.log(`解析到 ${calls.length} 个 s9J 调用`);

// argc 是 m6J[46] (=1) 的，视为实例方法
const instMethods = [];
for (const a of calls) {
  const argc = a[2];
  const nameArg = a[1];
  if (argc === 'm6J[46]' || argc === '1') {
    // 方法名可能是字面量或池访问
    let nm = null;
    const lm = nameArg.match(/^"([^"]+)"$/);
    if (lm) nm = lm[1];
    if (nm) instMethods.push(nm);
  }
}
console.log(`argc=1 实例方法（字面量名）: ${instMethods.length} 个`);
console.log('  ', [...new Set(instMethods)].join(', '));

// 统计：proto 键 21 个，实例方法是否也是 21 个？
const protoKeys = Object.keys(KM).filter(k => String(KM[k]) === '1');
console.log(`\nproto 键 ${protoKeys.length} 个，实例方法字面量 ${new Set(instMethods).size} 个`);

// 两者数量对不上 -> 有些实例方法的 name 是池访问，不是字面量
// 统计 argc=1 但 name 非字面量的
let nonLit = 0;
for (const a of calls) {
  const argc = a[2];
  if (argc !== 'm6J[46]' && argc !== '1') continue;
  if (!/^"[^"]+"$/.test(a[1])) nonLit++;
}
console.log(`argc=1 但方法名非字面量: ${nonLit} 个`);

// 输出所有 argc=1 的、带上下文的，供人看
console.log('\n=== argc=1 的所有调用（前 30）');
for (const a of calls.slice(0, 200)) {
  if (a[2] !== 'm6J[46]' && a[2] !== '1') continue;
  console.log(`  target=${a[0]}  name=${a[1]}  expect=${a[3]}`);
}
