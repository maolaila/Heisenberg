/**
 * patch_tools.js: 把工具里的硬编码基础路径改为「可移植」。
 *
 * 问题：render3.js / early.js / catch_at.js / track40.js / probe_l6*.js
 *       都硬编码了 BASE = 'D:\\gamehub-calc\\vendor-capture\\jili'
 *       交接方换目录就跑不起来。
 *
 * 改法：增加解析顺序
 *   1. 环境变量 BXS_BASE
 *   2. 工作目录同级存在 vendor-capture/jili
 *   3. 默认 D:\gamehub-calc\vendor-capture\jili
 *
 * 用法: node patch_tools.js <目录>
 */
const fs = require('fs');
const path = require('path');

const dir = process.argv[2] || 'D:\\bxs495\\code';
const FILES = ['render3.js', 'early.js', 'catch_at.js', 'track40.js',
               'probe_l6.js', 'probe_l6b.js', 'check_builtins.js',
               'check_keys.js', 'dump_l6obj.js', 'count_props.js',
               'trace_obj.js', 'inspect.js', 'watch.js', 'probe7.js'];

const RESOLVER = `
// ---- portable base resolver（交接用：允许换目录/换机器）
function findBase() {
  const cands = [];
  if (process.env.BXS_BASE) cands.push(process.env.BXS_BASE);
  // 本文件夹同级
  cands.push(path.join(__dirname, '..', 'vendor-capture', 'jili'));
  // 两层上级
  cands.push(path.join(__dirname, '..', '..', 'vendor-capture', 'jili'));
  cands.push(path.join(__dirname, '..', '..', '..', 'vendor-capture', 'jili'));
  // 默认
  cands.push('D:\\\\gamehub-calc\\\\vendor-capture\\\\jili');
  cands.push('C:\\\\gamehub-calc\\\\vendor-capture\\\\jili');
  for (const c of cands) {
    try { if (fs.existsSync(path.join(c, 'games'))) return c; } catch (e) {}
  }
  return cands[cands.length - 1];
}
`;

let patched = [];
let skipped = [];

for (const f of FILES) {
  const p = path.join(dir, f);
  if (!fs.existsSync(p)) { skipped.push(f + ' (缺)'); continue; }
  let t = fs.readFileSync(p, 'utf8');

  // 匹配 const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
  const re = /const BASE = 'D:\\\\gamehub-calc\\\\vendor-capture\\\\jili';/;
  if (!re.test(t)) {
    // 也匹配双引号变体
    const re2 = /const BASE = "D:\\\\gamehub-calc\\\\vendor-capture\\\\jili";/;
    if (!re2.test(t)) { skipped.push(f + ' (无 BASE)'); continue; }
    t = t.replace(re2, RESOLVER + '\nconst BASE = findBase();');
  } else {
    t = t.replace(re, RESOLVER + '\nconst BASE = findBase();');
  }

  // 在文件顶部确保 path 已 require
  if (!/require\(['"]path['"]\)/.test(t)) {
    t = t.replace(/^(const fs = require\(['"]fs['"]\);)/m,
                  "$1\nconst path = require('path');");
  }

  fs.writeFileSync(p, t, 'utf8');
  patched.push(f);
}

console.log(`已改 ${patched.length} 个:`);
for (const p of patched) console.log('  ' + p);
if (skipped.length) {
  console.log(`\n跳过 ${skipped.length} 个:`);
  for (const s of skipped) console.log('  ' + s);
}

// 语法自检
const cp = require('child_process');
let bad = [];
for (const f of patched) {
  const r = cp.spawnSync(process.execPath, ['--check', path.join(dir, f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(`${f}: ${(r.stderr||'').split('\n')[0]}`);
}
console.log(`\n语法自检: ${bad.length ? 'FAIL\n  ' + bad.join('\n  ') : 'PASS'}`);
