/**
 * 诊断上报调用的真实 AST 形态（为什么 outbound removed=[]）。
 */
const fs = require('fs');
const path = require('path');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';
const MAN = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));

const PATS = ['webservice', 'event/trigger', 'event/loading', 'googletagmanager', 'gtag', 'google-analytics', 'jscrambler'];

for (const f of MAN.files) {
  const obj = path.join(BASE, 'objects', f.original_sha256.slice(0,2), f.original_sha256);
  if (!fs.existsSync(obj)) continue;
  const src = fs.readFileSync(obj, 'utf8');
  console.log(`\n${'='.repeat(72)}\n${f.path}`);

  // 纯文本计数
  for (const p of PATS) {
    const n = src.split(p).length - 1;
    if (n) console.log(`  文本 "${p}": ${n}`);
  }

  let ast;
  try { ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true }); }
  catch (e) { console.log('  解析失败 ' + e.message); continue; }

  const hits = [];
  traverse(ast, {
    StringLiteral(p) {
      const v = p.node.value;
      if (!PATS.some(x => v.includes(x))) return;
      // 找最外层的语句
      let q = p;
      while (q.parent && !q.parentPath.isStatement()) q = q.parentPath;
      const stmt = q.parent && q.parent.type ? q : p;
      let code = '';
      try { code = generate(stmt.node || p.node, { compact: true }).code; } catch (e) { code = '?'; }
      hits.push({ v, code: code.slice(0, 260) });
    },
  });

  console.log(`  AST StringLiteral 命中 ${hits.length}`);
  const seen = new Set();
  for (const h of hits) {
    const k = h.code.slice(0, 100);
    if (seen.has(k)) continue;
    seen.add(k);
    console.log(`    str="${h.v.slice(0, 60)}"`);
    console.log(`      stmt: ${h.code}`);
    if (seen.size >= 4) break;
  }
}
