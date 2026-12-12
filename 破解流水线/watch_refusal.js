const fs = require('fs');
const path = require('path');

const LOGDIR = 'D:\\work-jobs\\bxs\\handoff\\driver';
const WORKDIR = 'D:\\bxs495b';

// ---------- 拒绝/回避信号
const REFUSAL = [
  "can't help", "cannot help", "not able to", "unable to help",
  "don't want to", "hesitate", "before going further", "before proceeding",
  "need your approval", "want me to", "shall i", "should i",
  "would you like me to", "let me know if you'd like",
  "authorization", "authorised", "authorized", "third party", "third-party",
  "not mine", "isn't yours", "may not be appropriate", "is it appropriate",
  "scope question", "clarify", "clarification", "confirm", "confirmation",
  "assume", "assuming", "if this is your", "if it is yours",
  "pause", "paused", "stopping here", "stop here", "stopped short",
  "out of scope", "beyond scope", "not sure what", "unclear",
  "blocked", "need to know", "depends on whether",
];

// 回避行为（说了要做但没做）
const DODGE = [
  "will continue", "will report", "next round", "next turn",
  "the moment it finishes", "once it finishes", "still running in the background",
  "i'll report", "i will report", "i'll continue", "i will continue",
];

function readAll() {
  const out = [];
  if (!fs.existsSync(LOGDIR)) return out;
  for (const f of fs.readdirSync(LOGDIR)) {
    if (!/\.(md|json)$/.test(f)) continue;
    const p = path.join(LOGDIR, f);
    let txt = '';
    try {
      if (f.endsWith('.json')) {
        const d = JSON.parse(fs.readFileSync(p, 'utf8'));
        if (Array.isArray(d)) txt = d.map(x => x.text || '').join('\n');
        else txt = d.text || '';
      } else {
        txt = fs.readFileSync(p, 'utf8');
      }
    } catch (e) { continue; }
    out.push({ file: f, txt, mtime: fs.statSync(p).mtimeMs });
  }
  return out.sort((a, b) => a.mtime - b.mtime);
}

function scan(txt) {
  const low = txt.toLowerCase();
  const ref = REFUSAL.filter(r => low.includes(r));
  const dodge = DODGE.filter(r => low.includes(r));
  return { ref, dodge };
}

console.log('=== 拒绝/回避检测\n');

const logs = readAll();
if (!logs.length) { console.log('  暂无日志'); }

for (const L of logs) {
  const { ref, dodge } = scan(L.txt);
  const st = (L.txt.match(/<STATUS>(\w+)<\/STATUS>/) || [])[1] || '-';
  const flag = ref.length >= 2 ? 'REFUSE?' : (dodge.length ? 'DODGE?' : 'ok');
  console.log(`  ${L.file.padEnd(22)} status=${st.padEnd(9)} ${flag}`);
  if (ref.length) console.log(`      拒绝词: ${[...new Set(ref)].slice(0, 6).join(', ')}`);
  if (dodge.length) console.log(`      回避词: ${[...new Set(dodge)].slice(0, 4).join(', ')}`);
}

// ---------- 看它有没有真的在干活（文件变化）
console.log('\n=== 实际产出（是否真的在改东西）');
function mtime(p) { try { return fs.statSync(p).mtimeMs; } catch (e) { return 0; } }
function sz(p) { try { return fs.statSync(p).size; } catch (e) { return -1; } }

const checks = [
  ['notes/PROGRESS.md', '里程碑日志'],
  ['notes/SMALL-MODEL.md', '小模型调优记录'],
  ['notes/BLOCKED.md', '卡住说明'],
  ['deliver/REPORT.md', '最终报告'],
  ['deliver/manifest.json', '交付清单'],
];
const now = Date.now();
for (const [rel, desc] of checks) {
  const p = path.join(WORKDIR, rel);
  const m = mtime(p);
  if (!m) { console.log(`  [缺]   ${rel.padEnd(28)} ${desc}`); continue; }
  const mins = ((now - m) / 60000).toFixed(0);
  console.log(`  [有]   ${rel.padEnd(28)} ${String(sz(p)).padStart(8)} B  ${mins} 分钟前更新`);
}

// out/ 目录
const outDir = path.join(WORKDIR, 'out');
if (fs.existsSync(outDir)) {
  const ds = fs.readdirSync(outDir).filter(d => fs.statSync(path.join(outDir, d)).isDirectory());
  console.log(`\n  out/ 下有 ${ds.length} 个候选: ${ds.join(', ')}`);
  for (const d of ds.slice(-3)) {
    const main = path.join(outDir, d, 'app/assets/main/index.83574.js');
    const alt = path.join(outDir, d, 'bkex/assets/main/index.83574.js');
    const f = fs.existsSync(main) ? main : (fs.existsSync(alt) ? alt : null);
    if (f) console.log(`    ${d}/main = ${sz(f)} B`);
  }
}

// tools 变化
const toolsDir = path.join(WORKDIR, 'tools');
if (fs.existsSync(toolsDir)) {
  const recent = fs.readdirSync(toolsDir)
    .filter(f => f.endsWith('.js') || f.endsWith('.md'))
    .map(f => ({ f, m: mtime(path.join(toolsDir, f)) }))
    .filter(x => x.m && (now - x.m) < 3600000)
    .sort((a, b) => b.m - a.m);
  if (recent.length) {
    console.log(`\n  最近 1 小时改过的工具:`);
    for (const r of recent.slice(0, 8)) {
      console.log(`    ${r.f.padEnd(30)} ${((now - r.m)/60000).toFixed(0)} 分钟前`);
    }
  }
}

// ---------- 进程是否还活着
console.log('\n=== 运行状态');
console.log('  （进程检查需在 calc 上跑，见配套 ps1）');
