/**
 * variants.js: 生成三个诊断变体，定位"慢"的确切成因。
 *   A: 只把 S8 从 1e9 降到 1e5
 *   B: 只把 L$(U3, z_) 换成 void 0（去掉每轮注册的定时器）
 *   C: 两者都做
 * 用法: node variants.js <in> <outdir>
 */
const fs = require('fs');
const path = require('path');

const [inp, outdir] = process.argv.slice(2);
const base = fs.readFileSync(inp, 'utf8');
fs.mkdirSync(outdir, { recursive: true });

const report = [];

function mk(name, fn) {
  const out = fn(base);
  const p = path.join(outdir, name + '.js');
  fs.writeFileSync(p, out, 'utf8');
  const same = out.length === base.length && out === base;
  report.push({ name, len: out.length, changed: !same });
}

// A: S8 上限降低
mk('A_lower_S8', s => s.replace(/j9M\s*=\s*1e9/g, 'j9M = 1e5'));

// B: 去掉每轮注册（把 L$(U3, z_) 变成 void 0）
mk('B_no_interval', s => s.replace(/L\$\(U3,\s*z_\)/g, 'void 0'));

// C: 两者都做
mk('C_both', s => s
  .replace(/j9M\s*=\s*1e9/g, 'j9M = 1e5')
  .replace(/L\$\(U3,\s*z_\)/g, 'void 0'));

for (const r of report) {
  console.log(`${r.name.padEnd(16)} len=${r.len} changed=${r.changed}`);
}

// 顺带确认命中次数
for (const [name, re] of [['j9M=1e9', /j9M\s*=\s*1e9/g], ['L$(U3,z_)', /L\$\(U3,\s*z_\)/g]]) {
  console.log(`模式 ${name} 命中 ${(base.match(re) || []).length} 处`);
}
