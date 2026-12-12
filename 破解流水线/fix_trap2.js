/**
 * fix_trap2.js: 修正 trap 的缓存污染。
 *
 * 实测证据（bis_G_trap 的 h1[j8] get trap）：
 *   case 0: e8 = p0[I1] ? 4 : 9;        // 有缓存走 4，否则走 9
 *   case 4: return p0[I1] || function(){return {};};
 *   case 9: p0[I1] = f3;                // ← 把槽位设成"返回 null 的桩"
 *           return L6hQW[R1]();          // ← 然后返回真构造函数
 *
 * f3 的定义： function f3(){ ... Z5 = null; return Z5; }  —— 永远返回 null
 *
 * 所以：
 *   首次访问 -> case 9 -> p0[I1] = f3（污染）-> 返回真值（本次正确）
 *   再次访问 -> case 0 判定 p0[I1] 存在 -> case 4 -> 返回 f3（桩！）
 *   调用 f3() 得 null，再调用 null() -> "is not a function"
 *
 * 修复：把缓存值设为真正的构造函数，而不是桩 f3。
 *   p0[I1] = f3;  ->  p0[I1] = L6hQW[R1]();
 * 并保留 case 4 的 fallback（防止 R1 对应项尚未就绪）。
 *
 * 用法: node fix_trap2.js <in> <out>
 */
const fs = require('fs');
const parser = require('@babel/parser');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_trap2.js <in> <out>'); process.exit(2); }

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 1) 把 p0[I1] = f3 改成缓存真构造函数
const re1 = /p0\[I1\]\s*=\s*f3\s*;/g;
const c1 = (s.match(re1) || []).length;
s = s.replace(re1, 'p0[I1] = L6hQW[R1]();');
console.log(`p0[I1] = f3  ->  p0[I1] = L6hQW[R1]()  : ${c1} 处`);

// 2) case 4 的 fallback 保留；但如果之前跑过 fix_trap.js，确保它存在
const re2 = /return\s+p0\[I1\]\s*;/g;
const c2 = (s.match(re2) || []).length;
if (c2) {
  s = s.replace(re2, 'return p0[I1] || function () { return {}; };');
  console.log(`return p0[I1]  ->  加 fallback  : ${c2} 处`);
} else {
  console.log('return p0[I1] 已带 fallback（无需再改）');
}

// 3) case 9 里 return L6hQW[R1]() 也要防 null
const re3 = /return\s+L6hQW\[R1\]\(\)\s*;/g;
const c3 = (s.match(re3) || []).length;
if (c3) {
  s = s.replace(re3, 'return L6hQW[R1]() || function () { return {}; };');
  console.log(`return L6hQW[R1]()  ->  加 fallback  : ${c3} 处`);
}

try {
  parser.parse(s, {
    sourceType: 'script',
    allowReturnOutsideFunction: true,
    plugins: ['optionalChaining', 'nullishCoalescingOperator'],
  });
  console.log('语法 OK');
} catch (e) {
  console.log('语法 FAIL: ' + e.message);
  process.exit(1);
}

fs.writeFileSync(outp, s, 'utf8');
console.log(`写出 ${outp}  ${before} -> ${s.length} chars`);
