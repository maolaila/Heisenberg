/**
 * 诊断：为什么 deflat=0 / outbound=[]。
 * 检查原始文件里状态机和上报点的真实形态。
 */
const fs = require('fs');
const path = require('path');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const MANIFEST = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match\\manifest.json';

const man = JSON.parse(fs.readFileSync(MANIFEST, 'utf8'));

const REPORT_PATTERNS = [
  'notification.jscrambler.com', 'jscrambler.com', 'webservice/event',
  'googletagmanager', 'google-analytics', 'gtag',
];

for (const f of man.files) {
  const obj = path.join(BASE, 'objects', f.original_sha256.slice(0, 2), f.original_sha256);
  if (!fs.existsSync(obj)) continue;
  const src = fs.readFileSync(obj, 'utf8');
  console.log(`\n${'='.repeat(70)}\n${f.path}`);
  console.log(`  大小 ${src.length}`);

  // 1. 状态机形态统计（正则粗查，只是看有没有）
  const forSwitch = (src.match(/for\s*\(\s*;[^)]*?!==\s*\d+\s*;\s*\)\s*\{\s*switch/g) || []).length;
  const forSwitch2 = (src.match(/for\s*\(\s*;[^)]*?;\s*\)\s*\{\s*switch/g) || []).length;
  const anySwitch = (src.match(/switch\s*\(/g) || []).length;
  console.log(`  for(;X!==N;)switch: ${forSwitch}`);
  console.log(`  for(;X;)switch:      ${forSwitch2}`);
  console.log(`  任意 switch:          ${anySwitch}`);

  // 2. 上报字符串
  for (const p of REPORT_PATTERNS) {
    const n = src.split(p).length - 1;
    if (n) console.log(`  上报 "${p}": ${n} 处`);
  }

  // 3. AST 层：找 for + switch
  let ast;
  try { ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true }); }
  catch (e) { console.log('  解析失败 ' + e.message); continue; }

  let cntFor = 0, cntForSwitch = 0, cntSwitchNumeric = 0;
  traverse(ast, {
    ForStatement(p) {
      cntFor++;
      const te = p.node.test;
      const body = p.node.body;
      const stmts = body.body || [body];
      if (te && stmts.length === 1 && stmts[0].type === 'SwitchStatement') cntForSwitch++;
    },
    SwitchStatement(p) {
      const d = p.node.discriminant;
      if (d && d.type === 'NumericLiteral') cntSwitchNumeric++;
    },
  });
  console.log(`  [AST] for: ${cntFor}  其中 body=switch: ${cntForSwitch}`);
  console.log(`  [AST] switch(数字): ${cntSwitchNumeric}`);

  // 4. 如果 forSwitch 有但 AST 没识别，打印一个样例
  if (cntForSwitch === 0 && forSwitch > 0) {
    const i = src.indexOf('for(');
    const j = src.search(/for\s*\(\s*;/);
    if (j >= 0) console.log(`  样例: ${JSON.stringify(src.slice(j, j + 220))}`);
  }
}
