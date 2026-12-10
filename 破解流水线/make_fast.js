/**
 * make_fast.js: 生成"诊断变体"，只把 U3 里的 1e9 改成 1e5。
 *
 * 目的：验证"除这段长空转外，其余代码能否正常跑到主场景"。
 * 这是诊断件，不是交付件。
 */
const fs = require('fs');
const path = require('path');

const [inp, outp] = process.argv.slice(2);
let s = fs.readFileSync(inp, 'utf8');

// 只针对 U3 里的 j9M = 1e9（S8 = j9M 紧跟其后）
const before1 = (s.match(/j9M\s*=\s*1e9/g) || []).length;
const before2 = (s.match(/1e9/g) || []).length;

// 精确匹配 U3 内的那个模式
s = s.replace(/j9M\s*=\s*1e9/g, 'j9M = 1e5');

const after2 = (s.match(/1e9/g) || []).length;

fs.writeFileSync(outp, s, 'utf8');
console.log(`j9M=1e9 命中 ${before1} 处（已改）`);
console.log(`全文 1e9: ${before2} -> ${after2}`);
console.log(`写出 ${outp} ${s.length} chars`);
