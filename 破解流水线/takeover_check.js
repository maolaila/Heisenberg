const fs = require('fs');
const path = require('path');
const cp = require('child_process');

const LOGDIR = 'D:\\work-jobs\\bxs\\handoff\\driver';
const WORKDIR = 'D:\\bxs495b';
const now = Date.now();

function mt(p) { try { return fs.statSync(p).mtimeMs; } catch (e) { return 0; } }
function mins(p) { const m = mt(p); return m ? (now - m) / 60000 : Infinity; }
function exists(p) { try { return fs.existsSync(p); } catch (e) { return false; } }

const R = [];   // 判定原因

// ---------- 1. BLOCKED
const blocked = path.join(WORKDIR, 'notes', 'BLOCKED.md');
if (exists(blocked)) {
  R.push({ why: 'BLOCKED.md 存在', detail: fs.readFileSync(blocked, 'utf8').slice(0, 300) });
}

// ---------- 2. DONE + deliver
const deliver = path.join(WORKDIR, 'deliver');
const report = path.join(deliver, 'REPORT.md');
const manifest = path.join(deliver, 'manifest.json');
const isDone = exists(report) && exists(manifest);

// ---------- 3. PROGRESS 停滞（缺文件时给 45 分钟宽限，从最新日志/工具改动算起）
const prog = path.join(WORKDIR, 'notes', 'PROGRESS.md');
let progMin = mins(prog);
const progLines = exists(prog) ? fs.readFileSync(prog, 'utf8').split('\n').filter(x => x.trim()).length : 0;

if (progMin === Infinity) {
  // 还没建 PROGRESS：用"最近任何活动"当起点，避免刚启动就误判
  const anyLog = exists(LOGDIR)
    ? Math.min(...fs.readdirSync(LOGDIR).map(f => mins(path.join(LOGDIR, f))))
    : Infinity;
  const toolsNow = exists(path.join(WORKDIR, 'tools'))
    ? Math.min(...fs.readdirSync(path.join(WORKDIR, 'tools'))
        .filter(f => fs.statSync(path.join(WORKDIR, 'tools', f)).isFile())
        .map(f => mins(path.join(WORKDIR, 'tools', f))))
    : Infinity;
  progMin = Math.min(anyLog, toolsNow);
  if (progMin > 45) {
    R.push({ why: `PROGRESS 缺失且 ${progMin.toFixed(0)} 分钟无活动`, detail: '0 行' });
  }
} else if (progMin > 45) {
  R.push({ why: `PROGRESS 停滞 ${progMin.toFixed(0)} 分钟`, detail: `${progLines} 行` });
}

// ---------- 4. out/ 不增
const outDir = path.join(WORKDIR, 'out');
let outDirs = [];
if (exists(outDir)) {
  outDirs = fs.readdirSync(outDir).filter(d => {
    try { return fs.statSync(path.join(outDir, d)).isDirectory(); } catch (e) { return false; }
  });
}
const newestOut = outDirs.length
  ? Math.min(...outDirs.map(d => mins(path.join(outDir, d))))
  : Infinity;
if (newestOut > 60 && !isDone) {
  R.push({ why: `out/ 无新目录 ${newestOut.toFixed(0)} 分钟`, detail: `现有: ${outDirs.join(',') || '无'}` });
}

// ---------- 5. 工具停滞
const toolsDir = path.join(WORKDIR, 'tools');
let newestTool = Infinity;
if (exists(toolsDir)) {
  for (const f of fs.readdirSync(toolsDir)) {
    const p = path.join(toolsDir, f);
    try { if (fs.statSync(p).isFile()) newestTool = Math.min(newestTool, mins(p)); } catch (e) {}
  }
}
if (newestTool > 90 && progMin > 90 && !isDone) {
  R.push({ why: `工具停滞 ${newestTool.toFixed(0)} 分钟`, detail: '' });
}

// ---------- 6. 日志拒绝词
const REF = ['can\'t help', 'cannot help', 'not able to', 'out of scope',
             'before going further', 'beyond scope'];
let refusalHits = [];
if (exists(LOGDIR)) {
  const fs2 = fs.readdirSync(LOGDIR).filter(f => /^l2-.*\.(md|json)$/.test(f));
  for (const f of fs2) {
    const p = path.join(LOGDIR, f);
    if (mins(p) > 120) continue;             // 只看最近 2 小时
    let t = '';
    try { t = fs.readFileSync(p, 'utf8').toLowerCase(); } catch (e) { continue; }
    for (const r of REF) if (t.includes(r)) refusalHits.push(`${f}:${r}`);
  }
}
if (refusalHits.length) {
  R.push({ why: '日志出现拒绝词', detail: refusalHits.slice(0, 4).join(', ') });
}

// ---------- 输出
console.log('=== 接手判定');
console.log(`  时间: ${new Date().toISOString().slice(0, 19)}`);
console.log(`  PROGRESS: ${progMin === Infinity ? '缺失' : progMin.toFixed(0) + ' 分钟前'} (${progLines} 行)`);
console.log(`  out/: ${outDirs.length} 个候选`);
console.log(`  tools 最新改动: ${newestTool === Infinity ? '无' : newestTool.toFixed(0) + ' 分钟前'}`);
console.log(`  deliver/: ${exists(deliver) ? '存在' : '缺'}`);

console.log('');
if (isDone) {
  console.log('  >>> DONE — 有 REPORT.md 和 manifest.json');
  for (const f of ['REPORT.md', 'manifest.json']) {
    const p = path.join(deliver, f);
    console.log(`      ${f}: ${fs.statSync(p).size} B`);
  }
  process.exit(0);
}

if (!R.length) {
  console.log('  >>> 继续等（未命中接手判据）');
  process.exit(0);
}

console.log('  >>> 接手！理由：');
for (const r of R) {
  console.log(`      - ${r.why}${r.detail ? '  [' + r.detail + ']' : ''}`);
}
process.exit(1);
