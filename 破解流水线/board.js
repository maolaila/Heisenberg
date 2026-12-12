const fs = require('fs');
const path = require('path');

const LOGDIR = 'D:\\work-jobs\\bxs\\handoff\\driver';

const ROUNDS = {
  1: '基线（未改）',
  11: '修工具 + 双树对照',
  2: '极小版本：清 U3 + 修访问器',
  3: '测真实就绪时刻',
  4: '根因修复（单点）',
  5: '删除上报代码',
  6: '仿真域名验证',
  7: '投毒四点 + 10 分钟长跑',
  8: '打包与报告',
};

const files = fs.existsSync(LOGDIR) ? fs.readdirSync(LOGDIR).filter(f => /^round\d+\.json$/.test(f)) : [];
const byRound = new Map();
for (const f of files) {
  try {
    const d = JSON.parse(fs.readFileSync(path.join(LOGDIR, f), 'utf8'));
    const prev = byRound.get(d.round);
    if (!prev || d.elapsed > 0) byRound.set(d.round, d);
  } catch (e) {}
}

console.log('=== 轮次看板\n');
const order = Object.keys(ROUNDS).map(Number).sort((a, b) => a - b);
for (const n of order) {
  const d = byRound.get(n);
  const desc = ROUNDS[n];
  if (!d) {
    console.log(`  [ ] R${String(n).padEnd(2)} ${desc.padEnd(28)} 未跑`);
    continue;
  }
  const txt = d.text || '';
  // 提取 SUMMARY 行
  const m = txt.match(/SUMMARY\s*[—-]\s*exceptions=(\S+)\s+failingLine=(\S+)\s+VERDICT=(\S+)/);
  const exc = m ? m[1] : (/\bexceptions?\s*[=:]\s*(\d+)/i.exec(txt) || [])[1] || '?';
  const vl = m ? m[3] : ((txt.match(/VERDICT\s*=\s*(\w+)/) || [])[1] || '?');
  const ok = /rc=0/.test(`rc=${d.rc}`);
  console.log(`  [${ok ? 'x' : '!'}] R${String(n).padEnd(2)} ${desc.padEnd(28)} ` +
              `${String(d.elapsed).padStart(6)}s  exceptions=${exc}  ${vl}`);
}

console.log('\n=== 详细');
for (const [n, d] of [...byRound].sort((a, b) => a[0] - b[0])) {
  const txt = (d.text || '');
  const head = txt.split('\n').filter(l => l.trim()).slice(0, 3).join(' / ').slice(0, 140);
  console.log(`\n  R${n} (${d.elapsed}s, ${d.chars} chars)`);
  console.log(`    ${head}`);
}
