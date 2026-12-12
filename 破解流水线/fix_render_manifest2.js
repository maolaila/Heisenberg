/**
 * fix_render_manifest2.js: 把 fallback 插到 manFiles 定义之后（修上一版位置错误）。
 * 可重复运行：先移除旧插入，再插入正确位置。
 */
const fs = require('fs');

const p = process.argv[2] || 'D:\\bxs495\\code\\render3.js';
let t = fs.readFileSync(p, 'utf8');

// 1) 移除上一版的错误插入
const bad = /\nif \(manFiles\.size === 0\) \{\n  const cands = \[path\.join\(WORK,'processed','manifest\.json'\), path\.join\(WORK,'files','manifest\.json'\)\];[\s\S]*?\n\}\n/;
if (bad.test(t)) {
  t = t.replace(bad, '\n');
  console.log('已移除旧的错误插入');
}

// 2) 找 manFiles 定义行
const defRe = /const manFiles = new Map\(\);(\s*\n\s*if \(fs\.existsSync\(path\.join\(WORK, 'manifest\.json'\)\)\) \{[\s\S]*?\n\})?/;
const m = t.match(defRe);
if (!m) {
  console.log('未找到 manFiles 定义，尝试更宽松匹配');
  const i = t.indexOf('const manFiles = new Map();');
  if (i < 0) { console.error('找不到 manFiles'); process.exit(1); }
  console.log('  位置 @' + i);
}

// 3) 在 manFiles 定义之后插入（用 indexOf + 行尾定位）
const anchorIdx = t.indexOf('const manFiles = new Map();');
if (anchorIdx < 0) { console.error('找不到锚点'); process.exit(1); }

// 找到该语句结束（下一个分号后的换行）
let endIdx = t.indexOf(';', anchorIdx);
// 若紧随其后是 if 块，跳过去
const after = t.slice(endIdx + 1);
const ifMatch = after.match(/^\s*\n\s*if \(fs\.existsSync\(path\.join\(WORK, 'manifest\.json'\)\)\)/);
if (ifMatch) {
  // 找到该 if 块的结束（配平大括号）
  let j = endIdx + 1 + ifMatch[0].length;
  j = t.indexOf('{', j);
  let d = 0;
  for (; j < t.length; j++) {
    if (t[j] === '{') d++;
    else if (t[j] === '}') { d--; if (d === 0) { j++; break; } }
  }
  endIdx = j - 1;
}

const fallback = `

// ---- 兼容交接目录：manifest 可能在 processed/ 或 files/ 下
if (manFiles.size === 0) {
  const manCands = [
    path.join(WORK, 'processed', 'manifest.json'),
    path.join(WORK, 'files', 'manifest.json'),
    path.join(WORK, 'manifest.json'),
  ];
  for (const mp of manCands) {
    if (!fs.existsSync(mp)) continue;
    try {
      const mm = JSON.parse(fs.readFileSync(mp, 'utf8'));
      for (const f of (mm.files || [])) manFiles.set(f.path, f);
      if (manFiles.size) { console.log('[manifest] ' + mp + ' -> ' + manFiles.size + ' 条'); break; }
    } catch (e) {}
  }
}
`;

t = t.slice(0, endIdx + 1) + fallback + t.slice(endIdx + 1);
fs.writeFileSync(p, t, 'utf8');
console.log('已插入 fallback（manFiles 定义之后）');

const cp = require('child_process');
const r = cp.spawnSync(process.execPath, ['--check', p], { encoding: 'utf8' });
console.log('语法:', r.status === 0 ? 'OK' : 'FAIL ' + (r.stderr || '').split('\n').slice(0,3).join(' | '));
