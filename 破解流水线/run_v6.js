/**
 * 按 manifest 跑 ast_deob6.js（v4），输出到 D:\gh-deliver\0495_v6\
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const UNPACK = 'D:\\work-jobs\\bxs\\unpack';
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';
const OUTROOT = process.argv[2] || 'D:\\gh-deliver\\0495_v6';
const ONLY = process.argv[3] || null;

const log = (...a) => console.log(...a);
const man = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));
let targets = man.files.filter(f => f.class === 'jscrambler' && !f.path.endsWith('.json'));
if (ONLY) targets = targets.filter(f => f.path.includes(ONLY));

log(`目标 ${targets.length} 个 -> ${OUTROOT}`);
const filesDir = path.join(OUTROOT, 'files');
fs.mkdirSync(filesDir, { recursive: true });

const results = [];
for (let i = 0; i < targets.length; i++) {
  const f = targets[i];
  const obj = path.join(BASE, 'objects', f.original_sha256.slice(0, 2), f.original_sha256);
  if (!fs.existsSync(obj)) { log(`[${i+1}] 缺文件 ${f.path}`); continue; }
  const dst = path.join(filesDir, f.path);
  fs.mkdirSync(path.dirname(dst), { recursive: true });

  log(`\n[${i + 1}/${targets.length}] ${f.path}`);
  const t0 = Date.now();
  const r = spawnSync(process.execPath, [path.join(UNPACK, 'ast_deob6.js'), obj, dst], {
    encoding: 'utf8', timeout: 900000, maxBuffer: 128 * 1024 * 1024,
  });
  const el = ((Date.now() - t0) / 1000).toFixed(1);
  const out = (r.stdout || '') + (r.stderr || '');
  out.split('\n').forEach(l => { if (l.trim()) log('  ' + l); });

  let rep = null;
  const m = out.match(/report: (\{[\s\S]*\})\s*$/m);
  if (m) { try { rep = JSON.parse(m[1]); } catch (e) {} }
  const ok = out.includes('最终语法 OK');

  results.push({ path: f.path, sha: f.original_sha256, syntax_ok: ok,
                 elapsed_s: el, report: rep, rc: r.status });
}

const allOk = results.length === targets.length && results.every(x => x.syntax_ok);
const outMan = {
  gid: 495, game: 'Boxing_King_Title_Match',
  generated: new Date().toISOString(),
  engine: 'ast-babel-v4',
  total_jscrambler: targets.length,
  handled: results.filter(x => x.syntax_ok).length,
  all_ok: allOk,
  files: results,
};
fs.writeFileSync(path.join(OUTROOT, 'manifest.json'), JSON.stringify(outMan, null, 1), 'utf8');

log(`\n=== ${outMan.handled}/${outMan.total_jscrambler} 语法通过, all_ok=${allOk}`);
for (const x of results) {
  const r2 = x.report || {};
  log(`  ${x.syntax_ok ? 'OK  ' : 'FAIL'} ${x.path.slice(0, 48).padEnd(48)} ` +
      `展平=${(r2.flatten||{}).flattened||0} 内联=${(r2.inline||{}).replaced||0} ` +
      `清=${(r2.cleanup||{}).removed||0} ${x.elapsed_s}s`);
}
