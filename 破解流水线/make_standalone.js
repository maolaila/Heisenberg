/**
 * make_standalone.js: 把 bxs495b 修成真正自包含。
 *
 * Claude 第 1 轮指出的两个真问题：
 *   1. render3.js 依赖外部 capture 存储（games/<gid>/page.html + manifest.jsonl + objects/）
 *   2. build/ 里是"处理后"的版本，缺"原版"对照
 *
 * 修法：
 *   A. 把 495 的 page.html / manifest.jsonl / objects（只挑用到的）搬进 bxs495b/capture/
 *   B. render3.js 优先用本文件夹的 capture/
 *   C. 同时提供 original/（原版 5 个文件）与 build/（处理后 5 个）
 *   D. 明确 ORIGINAL / CURRENT 两种模式
 */
const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495b';
const SRC_V1 = 'D:\\bxs495';
const CAPTURE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const GID = '495';

// ---------- A. 建 capture/
const capRoot = path.join(OUT, 'capture');
fs.mkdirSync(capRoot, { recursive: true });

// page.html
const pageSrc = path.join(CAPTURE, 'games', GID, 'page.html');
if (fs.existsSync(pageSrc)) {
  fs.copyFileSync(pageSrc, path.join(capRoot, 'page.html'));
  console.log('page.html -> capture/');
}

// manifest.jsonl（合并三个站点，按 URL 路径去重）
const merged = new Map();
for (const site of ['full', 'full-heibao', 'client-en']) {
  const mp = path.join(CAPTURE, 'games', GID, site, 'manifest.jsonl');
  if (!fs.existsSync(mp)) continue;
  for (const line of fs.readFileSync(mp, 'utf8').split('\n')) {
    if (!line.trim()) continue;
    let d; try { d = JSON.parse(line); } catch (e) { continue; }
    const m = (d.u || '').match(/^https?:\/\/[^/]+\/(.+)$/);
    if (!m || !d.sha256) continue;
    const rel = m[1].split('?')[0];
    if (!merged.has(rel)) merged.set(rel, { u: d.u, sha256: d.sha256, len: d.len });
  }
}
const manLines = [...merged.values()].map(v => JSON.stringify(v));
fs.writeFileSync(path.join(capRoot, 'manifest.jsonl'), manLines.join('\n') + '\n', 'utf8');
console.log(`manifest.jsonl -> capture/  ${manLines.length} 条`);

// objects/（只复制会被请求到的，避免搬 9.77GB）
// 先算：manifest 里所有条目的 sha，但只复制实际会用到的扩展名
const WANT_EXT = /\.(js|json|css|html|png|webp|jpg|mp3|ttf|woff2?|wasm|bin|cconb|plist|astc|mp4|ico|svg)$/i;
let copiedObj = 0, copiedBytes = 0;
const objRoot = path.join(capRoot, 'objects');
fs.mkdirSync(objRoot, { recursive: true });

for (const [rel, info] of merged) {
  if (!WANT_EXT.test(rel)) continue;
  const sha = info.sha256 || '';
  if (!sha) continue;
  const s = path.join(CAPTURE, 'objects', sha.slice(0, 2), sha);
  if (!fs.existsSync(s)) continue;
  const d = path.join(objRoot, sha.slice(0, 2), sha);
  fs.mkdirSync(path.dirname(d), { recursive: true });
  fs.copyFileSync(s, d);
  copiedObj++;
  copiedBytes += fs.statSync(s).size;
}
console.log(`objects/ ${copiedObj} 个, ${(copiedBytes/1048576).toFixed(1)} MB`);

// ---------- B. 补 original/
const NEED = [
  'bkex/assets/main/index.83574.js',
  'bkex/assets/game/index.75181.js',
  'aeon/3.8/web-mobile/src/chunks/bundle.45ecb.js',
  'aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js',
  'commom_v3_1.0.10.js',
];
const mapPath = (p) => p.replace(/^bkex\//, 'app/');

const origRoot = path.join(OUT, 'original');
let origCopied = 0;
for (const rel of NEED) {
  // 从 v1 的 source/ 复制（那里是原版）
  const s = path.join(SRC_V1, 'source', rel);
  if (!fs.existsSync(s)) { console.log(`  MISS source ${rel}`); continue; }
  const d = path.join(origRoot, mapPath(rel));
  fs.mkdirSync(path.dirname(d), { recursive: true });
  fs.copyFileSync(s, d);
  origCopied++;
}
console.log(`original/ ${origCopied} / ${NEED.length}`);

// ---------- C. 修 render3.js：优先用本文件夹的 capture/
const r3 = path.join(OUT, 'tools', 'render3.js');
let t = fs.readFileSync(r3, 'utf8');
const before = t;

// 改 findBase：优先本文件夹的 capture/
const newFindBase = `
function findBase() {
  const cands = [];
  // 1) 本文件夹自带的 capture/
  cands.push(path.join(__dirname, '..', 'capture'));
  // 2) 环境变量
  if (process.env.BXS_CAPTURE) cands.push(process.env.BXS_CAPTURE);
  // 3) 旧的 vendor-capture 约定（向上找）
  cands.push(path.join(__dirname, '..', 'vendor-capture', 'bundle'));
  cands.push(path.join(__dirname, '..', '..', 'vendor-capture', 'bundle'));
  cands.push('D:\\\\build-cache\\\\vendor-capture\\\\bundle');
  cands.push('D:\\\\gamehub-calc\\\\vendor-capture\\\\jili');
  // 4) 只要有 page.html 或 manifest.jsonl 就算命中
  for (const c of cands) {
    try {
      if (fs.existsSync(path.join(c, 'page.html'))) return c;
      if (fs.existsSync(path.join(c, 'manifest.jsonl'))) return c;
      if (fs.existsSync(path.join(c, 'games'))) return c;
    } catch (e) {}
  }
  return cands[0];
}
`;

// 替换已有的 findBase
const fbRe = /\/\/ ---- portable base resolver[\s\S]*?\nconst BASE = findBase\(\);/;
if (fbRe.test(t)) {
  t = t.replace(fbRe, newFindBase + '\nconst BASE = findBase();');
  console.log('已替换 findBase（优先 capture/）');
} else {
  console.log('未找到 findBase 块，尝试直接替换 BASE 定义');
  t = t.replace(/const BASE = findBase\(\);/, newFindBase + '\nconst BASE = findBase();');
}

// 改 games/<gid>/ 的路径解析：兼容"扁平 capture/"（manifest.jsonl 在根）
// 原代码：path.join(BASE,'games',String(GID),site,'manifest.jsonl')
// 新增 fallback：path.join(BASE,'manifest.jsonl')
t = t.replace(
  /for \(const site of \['full', 'full-heibao', 'client-en'\]\) \{\s*\n\s*const mp = path\.join\(BASE, 'games', String\(GID\), site, 'manifest\.jsonl'\);/,
  `// 兼容两种布局：capture/ 下直接有 manifest.jsonl，或 capture/games/<gid>/<site>/
  const flatMan = path.join(BASE, 'manifest.jsonl');
  if (fs.existsSync(flatMan)) {
    for (const line of fs.readFileSync(flatMan, 'utf8').split('\\n')) {
      if (!line.trim()) continue;
      let d; try { d = JSON.parse(line); } catch (e) { continue; }
      const m = (d.u || '').match(/^https?:\\/\\/[^/]+\\/(.+)$/);
      if (!m || !d.sha256) continue;
      const rel = m[1].split('?')[0];
      if (idx.has(rel)) continue;
      const obj = path.join(BASE, 'objects', d.sha256.slice(0, 2), d.sha256);
      if (fs.existsSync(obj)) idx.set(rel, obj);
      relSet.add(rel);
    }
  }
  for (const site of ['full', 'full-heibao', 'client-en']) {
    const mp = path.join(BASE, 'games', String(GID), site, 'manifest.jsonl');`
);

// page.html 的路径也要兼容扁平
t = t.replace(
  /const page = path\.join\(BASE, 'games', String\(GID\), 'page\.html'\);/g,
  `let page = path.join(BASE, 'page.html');
      if (!fs.existsSync(page)) page = path.join(BASE, 'games', String(GID), 'page.html');`
);
// 上面替换会让 const 变 let，如果原代码后面用 page 变量要保证一致
t = t.replace(/let page = path\.join\(BASE, 'page\.html'\);\s*\n\s*if \(!fs\.existsSync\(page\)\) page = path\.join\(BASE, 'games', String\(GID\), 'page\.html'\);\s*\n\s*res\.writeHead\(200,\{'Content-Type':'text\/html; charset=utf-8'\}\);\s*\n\s*res\.end\(fs\.readFileSync\(page\)\); return; \}/g,
  `let page = path.join(BASE, 'page.html');
      if (!fs.existsSync(page)) page = path.join(BASE, 'games', String(GID), 'page.html');
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
      res.end(fs.readFileSync(page)); return; }`);

// 支持 original/ 与 build/ 两种待测目录
t = t.replace(
  /const FILES_DIR = fs\.existsSync\(path\.join\(WORK, 'files'\)\) \? 'files'\s*\n\s*: \(fs\.existsSync\(path\.join\(WORK, 'processed'\)\) \? 'processed' : null\);/,
  `const FILES_DIR = fs.existsSync(path.join(WORK, 'files')) ? 'files'
  : (fs.existsSync(path.join(WORK, 'processed')) ? 'processed'
  : (fs.existsSync(path.join(WORK, 'build')) ? 'build'
  : (fs.existsSync(path.join(WORK, 'original')) ? 'original' : null)));`
);

if (t !== before) fs.writeFileSync(r3, t, 'utf8');

const cp = require('child_process');
const chk = cp.spawnSync(process.execPath, ['--check', r3], { encoding: 'utf8' });
console.log(`render3.js 语法: ${chk.status === 0 ? 'OK' : 'FAIL ' + (chk.stderr||'').split('\n')[0]}`);

// ---------- D. 更新 HOWTO
const hp = path.join(OUT, 'notes', 'HOWTO.md');
let h = fs.readFileSync(hp, 'utf8');
if (!h.includes('original/')) {
  h = h.replace('# Running the inspection tools', `# Running the inspection tools

## Two trees to compare

| dir | what it is |
|---|---|
| \`original/\` | the compiler output, unmodified |
| \`build/\` | our edited output |

Both are laid out under the same relative paths, so the inspector can run against either
by passing a workdir that contains them.
`);
  fs.writeFileSync(hp, h, 'utf8');
  console.log('已更新 HOWTO');
}

// ---------- 统计
function walk(d, out = []) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    if (e.name === 'node_modules') continue;
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p, out); else out.push(p);
  }
  return out;
}
const all = walk(OUT);
let bytes = 0; for (const f of all) bytes += fs.statSync(f).size;
console.log(`\n=== ${OUT}`);
console.log(`  ${all.length} files, ${(bytes/1048576).toFixed(1)} MB`);
console.log(`  capture/ ${walk(path.join(OUT,'capture')).length} 个`);
console.log(`  original/ ${walk(path.join(OUT,'original')).length} 个`);
console.log(`  build/ ${walk(path.join(OUT,'build')).length} 个`);
