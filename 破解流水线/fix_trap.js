/**
 * fix_trap.js: 按 claude 的根因方案，改 Proxy get trap 的返回值。
 *
 * 依据（claude 原话）：
 *   inside the `L6hQW[522635]` Proxy builder:
 *     return p0[I1];  ->  return p0[I1] || function(){ return {}; };
 *   The `[40]`/`[748]`/`[97]`… keys are all decoys hitting the same get trap;
 *   no call-site guards, no pre-warming, no ordering fix needed.
 *
 * 原理：
 *   h1[j8] = function (Z_, I1) { ... case 4: return p0[I1]; case 9: p0[I1] = f3; return L6hQW[R1](); }
 *   槽位未就绪时 p0[I1] 是 f3 的返回值 null -> 调用 null() 抛 TypeError。
 *   改成 p0[I1] || function(){return {};} 后，未就绪时返回一个空函数，调用不抛。
 *
 * 用法: node fix_trap.js <in> <out>
 */
const fs = require('fs');
const parser = require('@babel/parser');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_trap.js <in> <out>'); process.exit(2); }

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 精确匹配 case 4: return p0[I1];  （带任意空白/换行）
const patterns = [
  /return\s+p0\[I1\]\s*;/g,
  /return\s+p0\[\s*I1\s*\]\s*;/g,
];

let hits = 0;
for (const re of patterns) {
  const m = s.match(re);
  if (m) { hits = m.length; break; }
}
console.log(`命中 "return p0[I1];" : ${hits} 处`);

if (!hits) {
  // 打印附近上下文，便于人工核对
  const i = s.indexOf('p0[I1]');
  console.log('未命中，p0[I1] 出现位置:');
  let pos = 0, k = 0;
  while ((pos = s.indexOf('p0[I1]', pos)) >= 0 && k < 6) {
    const ctx = s.slice(Math.max(0, pos - 90), pos + 60).replace(/\s+/g, ' ');
    console.log(`  @${pos}: ...${ctx}...`);
    pos += 5; k++;
  }
  process.exit(1);
}

// 执行替换：保留原表达式，加 || fallback
s = s.replace(/return\s+p0\[\s*I1\s*\]\s*;/g,
              'return p0[I1] || function () { return {}; };');

const after = (s.match(/p0\[I1\]\s*\|\|\s*function/g) || []).length;
console.log(`替换后 : ${after} 处`);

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
