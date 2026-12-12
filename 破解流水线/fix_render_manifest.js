/**
 * fix_render_manifest.js: render3 读 manifest 时也要兼容 processed/ 目录。
 *
 * 现状：manFiles 只从 path.join(WORK,'manifest.json') 读。
 *       交接文件夹把 manifest 放在 processed/manifest.json。
 * 结果：manFiles 空 -> 即使 FILES_DIR=processed 也不会替换文件 -> 跑的是原版。
 *
 * 用法: node fix_render_manifest.js <render3.js>
 */
const fs = require('fs');

const p = process.argv[2] || 'D:\\bxs495\\code\\render3.js';
if (!fs.existsSync(p)) { console.error('找不到 ' + p); process.exit(1); }

let t = fs.readFileSync(p, 'utf8');
const before = t;

// 找到读取 manifest 的那段（形如 if (fs.existsSync(path.join(WORK,'manifest.json')))）
const re = /if\s*\(\s*fs\.existsSync\(path\.join\(WORK,\s*'manifest\.json'\)\)\s*\)\s*\{[\s\S]{0,400}?\}/;
const m = t.match(re);

if (m) {
  console.log('找到 manifest 读取段：');
  console.log('  ' + m[0].replace(/\n/g, '\n  ').slice(0, 500));

  // 在它后面追加：如果 manFiles 仍为空，尝试 processed/manifest.json 和 files/manifest.json
  const fallback = `
// ---- 兼容交接目录：manifest 可能在 files/ 或 processed/ 下
if (manFiles.size === 0) {
  const cands = [
    path.join(WORK, 'processed', 'manifest.json'),
    path.join(WORK, 'files', 'manifest.json'),
  ];
  for (const mp of cands) {
    if (!fs.existsSync(mp)) continue;
    try {
      const mm = JSON.parse(fs.readFileSync(mp, 'utf8'));
      for (const f of (mm.files || [])) manFiles.set(f.path, f);
      if (manFiles.size) { console.log('[manifest] 从 ' + mp + ' 读取 ' + manFiles.size + ' 条'); break; }
    } catch (e) {}
  }
}
`;
  t = t.replace(re, m[0] + fallback);
} else {
  console.log('未匹配 manifest 读取段，尝试直接插到 useTreated 之后');
  const anchor = /const useTreated = WORK !== 'ORIGINAL' && FILES_DIR !== null;/;
  if (anchor.test(t)) {
    t = t.replace(anchor, `const useTreated = WORK !== 'ORIGINAL' && FILES_DIR !== null;
${'' /* fallback 见下 */}
if (manFiles.size === 0) {
  const cands = [path.join(WORK,'processed','manifest.json'), path.join(WORK,'files','manifest.json')];
  for (const mp of cands) {
    if (!fs.existsSync(mp)) continue;
    try {
      const mm = JSON.parse(fs.readFileSync(mp,'utf8'));
      for (const f of (mm.files || [])) manFiles.set(f.path, f);
      if (manFiles.size) { console.log('[manifest] ' + mp + ' -> ' + manFiles.size + ' 条'); break; }
    } catch(e) {}
  }
}`);
  } else {
    console.log('！！两处都没匹配，需人工检查');
    process.exit(1);
  }
}

if (t === before) {
  console.log('未改动');
} else {
  fs.writeFileSync(p, t, 'utf8');
  console.log('已写入');
}

const cp = require('child_process');
const r = cp.spawnSync(process.execPath, ['--check', p], { encoding: 'utf8' });
console.log('语法:', r.status === 0 ? 'OK' : 'FAIL ' + (r.stderr || '').split('\n')[0]);
