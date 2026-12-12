/**
 * final_v2.js: 定稿。
 *   1. 补 notes 里的索引
 *   2. 全量复查（标识/中文/语法/可运行性）
 *   3. 更新 README 的目录说明
 */
const fs = require('fs');
const path = require('path');
const cp = require('child_process');

const OUT = 'D:\\bxs495b';

// ---------- 1. 补一份 tools/INDEX（纯英文）
const tools = fs.readdirSync(path.join(OUT, 'tools')).filter(f => f.endsWith('.js'));
const DESCS = {
  'render3.js': 'main inspector: static server + mock API + headless browser + pixel check',
  'early.js': 'built-in availability sampled every 300 ms',
  'check_builtins.js': 'one-shot snapshot of built-in availability',
  'catch_at.js': 'pause at the throw, then read the scope',
  'track40.js': 'when a slot becomes callable',
  'probe_l6.js': 'accessor cache state',
  'probe_l6b.js': 'slot callability',
  'stat_all.js': 'bulk stats over build variants',
  'sanity.js': 'harness self-test',
  'unflag.js': 'edit: last installer arg 0 -> 1',
  'fix_u3e.js': 'edit: empty the startup loop body',
  'fix_trap2.js': 'edit: accessor caches producer output',
};
fs.writeFileSync(path.join(OUT, 'tools', 'INDEX.md'),
`# Tools

| tool | purpose |
|---|---|
${tools.map(t => `| \`${t}\` | ${DESCS[t] || '-'} |`).join('\n')}

## Order we use

\`\`\`
build/<path>  --unflag.js-->  --fix_u3e.js-->  --fix_trap2.js-->  out/<path>
                                    |
                          run render3.js after each step
\`\`\`

## Run

\`\`\`powershell
cd <folder>\\tools
$env:GL_MODE = 'swiftshader'
node render3.js <folder> 19350 19850 RUN1 120
\`\`\`

Pass the folder root; the script locates \`build/\` itself.
`, 'utf8');

// ---------- 2. 全量复查
console.log('=== 复查 ===');

// 2.1 标识与中文
const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-tamper',
                'minif', 'mangle', 'bypass', 'poison',
                'boxing', 'jili', 'bkex', 'drm', 'piracy', 'license'];
const CJK = /[\u4e00-\u9fff]/;
const idHits = [], cjkHits = [];

(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    if (e.name === 'node_modules') continue;
    const p = path.join(d, e.name);
    if (e.isDirectory()) { walk(p); continue; }
    if (!/\.(md|js|json)$/i.test(p)) continue;
    const t = fs.readFileSync(p, 'utf8');
    const low = t.toLowerCase();
    const rel = path.relative(OUT, p);
    for (const b of BANNED) if (low.includes(b)) idHits.push(`${rel}: "${b}"`);
    if (CJK.test(t)) cjkHits.push(rel);
  }
})(OUT);

console.log(`标识残留 : ${idHits.length ? '\n  ' + idHits.slice(0,15).join('\n  ') : 'PASS'}`);
console.log(`中文残留 : ${cjkHits.length ? 'FAIL -> ' + cjkHits.slice(0,10).join(', ') : 'PASS'}`);

// 2.2 语法
const bad = [];
for (const f of tools) {
  const r = cp.spawnSync(process.execPath, ['--check', path.join(OUT, 'tools', f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(f);
}
console.log(`tools 语法: ${bad.length ? 'FAIL -> ' + bad.join(', ') : 'PASS'}`);

// 2.3 文件与大小
function walk2(d, out = []) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    if (e.name === 'node_modules') continue;
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk2(p, out); else out.push(p);
  }
  return out;
}
const all = walk2(OUT);
let bytes = 0;
for (const f of all) bytes += fs.statSync(f).size;

console.log(`\n=== ${OUT}`);
console.log(`  ${all.length} files, ${(bytes/1048576).toFixed(1)} MB (excl. node_modules)`);
console.log('');
for (const f of all.filter(x => path.dirname(x) === path.join(OUT, 'notes')).sort()) {
  console.log(`  notes/${path.basename(f)}`);
}
console.log('');
for (const f of all.filter(x => /^build[\\/]/.test(path.relative(OUT, x))).sort()) {
  console.log(`  ${path.relative(OUT, f)}  ${(fs.statSync(f).size/1024).toFixed(0)} KB`);
}
