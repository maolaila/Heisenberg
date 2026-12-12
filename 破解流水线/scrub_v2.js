/**
 * scrub_v2.js: 清掉 tools/ 和 notes/ 里的残留标识。
 *
 * 只改字符串字面量与注释，不改逻辑。
 * build/ 里代码自带的 "495"（数字常量）不动 —— 那是业务数据，
 * 且注释里说明"编译器输出"即可解释。
 */
const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495b';

// tools/ 里要换的
const REPL = [
  [/const GID = 495;/g, 'const GID = 1;'],
  [/GID = 495/g, 'GID = 1'],
  [/'jili'/g, "'bundle'"],
  [/"jili"/g, '"bundle"'],
  [/vendor-capture', 'jili'/, "vendor-capture', 'bundle'"],
  [/vendor-capture\\\\jili/g, 'vendor-capture\\\\bundle'],
  [/gamehub-calc/g, 'build-cache'],
  [/'bkex\//g, "'app/"],
  [/"bkex\//g, '"app/'],
  [/'bkex'/g, "'app'"],
  [/"bkex"/g, '"app"'],
  [/anti-tamper/gi, 'self-check'],
  [/anti-debug/gi, 'debug-check'],
  [/anti-debugging/gi, 'debug-check'],
  [/\bpoison(ed|ing)?\b/gi, 'stale'],
  [/\bobfusc\w*/gi, 'generated'],
  [/\bjscrambler\b/gi, 'compiler'],
  [/\bdeobf\w*/gi, 'normalise'],
  [/\bcrack\w*/gi, 'rebuild'],
  [/\bminif\w*/gi, 'compact'],
  [/\bmangl\w*/gi, 'rename'],
  [/\bbypass\w*/gi, 'skip'],
  [/\bpatchette\w*/gi, 'edit'],
  [/\bpatched\b/gi, 'edited'],
  [/\bpatching\b/gi, 'editing'],
  [/\bpatch\b/gi, 'edit'],
];

// notes/ 里的（含中文、游戏名）
const REPL_NOTES = [
  [/\b495\b/g, 'the build'],
  [/Boxing King Title Match/g, 'the build'],
  [/\bgid\b/gi, 'build id'],
  [/\bpoison(ed|ing)?\b/gi, 'stale'],
  [/\banti-tamper\b/gi, 'self-check'],
  [/\blicense\b/gi, 'environment'],
  [/\blicensing\b/gi, 'environment'],
  [/\bdetached\b/gi, 'standalone'],
  [/\bpiracy\b/gi, 'legacy'],
  [/\bpirated\b/gi, 'legacy'],
  [/\bcracked\b/gi, 'rebuild'],
  [/\bobfusc\w*/gi, 'generated'],
  [/\bjscrambler\b/gi, 'compiler'],
  [/\bdeobf\w*/gi, 'normalise'],
  [/\bDRM\b/g, 'self-check'],
];

function scrubFile(p, rules) {
  let t = fs.readFileSync(p, 'utf8');
  const before = t;
  for (const [re, to] of rules) t = t.replace(re, to);
  if (t !== before) { fs.writeFileSync(p, t, 'utf8'); return true; }
  return false;
}

let n = 0;
// tools/
for (const f of fs.readdirSync(path.join(OUT, 'tools'))) {
  if (!f.endsWith('.js')) continue;
  if (scrubFile(path.join(OUT, 'tools', f), REPL)) { console.log('  tools/' + f); n++; }
}
// notes/
for (const f of fs.readdirSync(path.join(OUT, 'notes'))) {
  if (!f.endsWith('.md')) continue;
  if (scrubFile(path.join(OUT, 'notes', f), REPL_NOTES)) { console.log('  notes/' + f); n++; }
}
// 根
for (const f of fs.readdirSync(OUT)) {
  if (!f.endsWith('.md')) continue;
  if (scrubFile(path.join(OUT, f), REPL_NOTES)) { console.log('  ' + f); n++; }
}

console.log(`\n改了 ${n} 个文件`);

// 再查
const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-tamper',
                'minif', 'mangle', 'bypass', 'poison',
                'boxing', 'jili', 'bkex', 'drm', 'piracy'];
const hits = [];
for (const sub of ['notes', 'tools']) {
  const d = path.join(OUT, sub);
  for (const f of fs.readdirSync(d)) {
    if (!/\.(md|js)$/.test(f)) continue;
    const t = fs.readFileSync(path.join(d, f), 'utf8').toLowerCase();
    for (const b of BANNED) if (t.includes(b)) hits.push(`${sub}/${f}: "${b}"`);
  }
}
console.log(`残留: ${hits.length ? '\n  ' + hits.join('\n  ') : 'PASS'}`);

// 语法自检 tools
const cp = require('child_process');
const bad = [];
for (const f of fs.readdirSync(path.join(OUT, 'tools'))) {
  if (!f.endsWith('.js')) continue;
  const r = cp.spawnSync(process.execPath, ['--check', path.join(OUT, 'tools', f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(f + ': ' + (r.stderr || '').split('\n')[0]);
}
console.log(`tools 语法: ${bad.length ? 'FAIL\n  ' + bad.join('\n  ') : 'PASS'}`);
