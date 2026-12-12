/**
 * optcall.js: 把 L6hQW.L6()[N]() 改成 L6hQW.L6()[N]?.()
 *
 * 依据（实测）：
 *   页面代码在 L5196 读 L6hQW.L6()[40] 时该槽位还不可调用（时序问题），
 *   抛 TypeError 后整个后续执行中断。
 *   而 991ms 之后同一次 L6hQW.L6() 调用里 [40] 是 function。
 *
 * 用可选调用运算符：可调用则调用，不可调用返回 undefined（不抛）。
 * 这是纯语法层改动，不改变任何业务逻辑。
 *
 * 用法: node optcall.js <in> <out>
 */
const fs = require('fs');
const parser = require('@babel/parser');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node optcall.js <in> <out>'); process.exit(2); }

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 统计命中
const re = /L6hQW\.L6\(\)\[(\d+)\]\(\)/g;
const hits = [...s.matchAll(re)];
console.log(`命中 L6hQW.L6()[N]() : ${hits.length} 处`);

// 替换为可选调用
s = s.replace(re, 'L6hQW.L6()[$1]?.()');
const after = (s.match(/L6hQW\.L6\(\)\[\d+\]\?\.\(\)/g) || []).length;
console.log(`替换后可选调用 : ${after} 处`);

// 也处理 r8k / H5Z 包裹的形式：L6hQW.r8k(L6hQW.L6()[N](), ...)
// 上面的正则已覆盖（内层 [N]() 被改掉）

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
