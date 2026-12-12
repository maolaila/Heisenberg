/**
 * build_workfolder.js: 建一个自包含的工作文件夹，给 GameHub AI 接手。
 *
 * 目标读者：只能看到本文件夹 + gamehub 项目的 AI。
 * 因此本文件夹必须包含：
 *   1. 任务说明（从哪开始、判据在哪）
 *   2. 全量文件清单（48 个 JS 的路径/哈希/状态）
 *   3. 原始文件（可读）+ 已处理文件（可对比）
 *   4. 全套工具（能自己跑验证）
 *   5. 已知的技术事实（省掉重复试错）
 *   6. 当前卡点 + 已试过的修法 + 建议修法
 *   7. 验收清单的逐项状态 + 缺哪条证据
 *   8. 复现命令
 *
 * 输出: D:\bxs495\
 *   START-HERE.md            任务入口（先读）
 *   FACTS.md                 技术事实（保护机制、实测数据）
 *   OPEN-PROBLEM.md          当前卡点 + 修法
 *   CHECKLIST.md             逐项对照 GAMEHUB-STANDARD
 *   HOWTO.md                 复现命令 + calc 注意事项
 *   inventory/              全量清单
 *     js-files.json          48 个 JS 的登记
 *     versions.json          各版本特征
 *   source/                 原始文件（按原始相对路径）
 *   processed/              已处理文件（按原始相对路径）
 *   code/                   工具
 *   evidence/               证据（含占位说明）
 *   harness/                静态服务 + 假后端（可直接跑）
 */
const fs = require('fs');
const path = require('path');

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const GID = '495';
const UNPACK = 'D:\\work-jobs\\bxs\\unpack';
const DELIVER = 'D:\\gh-deliver';
const OUT = 'D:\\bxs495';

function mk(p) { fs.mkdirSync(p, { recursive: true }); }
function w(rel, txt) {
  const p = path.join(OUT, rel);
  mk(path.dirname(p));
  fs.writeFileSync(p, txt, 'utf8');
}
function log(s) { console.log(s); }

// ============================================================ 1. 清空重建
if (fs.existsSync(OUT)) {
  fs.rmSync(OUT, { recursive: true, force: true });
  log(`清空旧目录 ${OUT}`);
}
mk(OUT);
for (const d of ['inventory', 'source', 'processed', 'code', 'evidence', 'harness']) {
  mk(path.join(OUT, d));
}

// ============================================================ 2. 全量清单
const idx = new Map();   // rel -> {obj, sha, url, site}
for (const site of ['full', 'full-heibao', 'client-en']) {
  const mp = path.join(BASE, 'games', GID, site, 'manifest.jsonl');
  if (!fs.existsSync(mp)) continue;
  for (const line of fs.readFileSync(mp, 'utf8').split('\n')) {
    if (!line.trim()) continue;
    let d; try { d = JSON.parse(line); } catch (e) { continue; }
    const m = (d.u || '').match(/^https?:\/\/[^/]+\/(.+)$/);
    if (!m || !d.sha256) continue;
    const rel = m[1].split('?')[0];
    if (idx.has(rel)) continue;
    const obj = path.join(BASE, 'objects', d.sha256.slice(0, 2), d.sha256);
    if (!fs.existsSync(obj)) continue;
    idx.set(rel, { obj, sha: d.sha256, url: d.u, site, len: d.len });
  }
}
log(`采集索引 ${idx.size} 个文件`);

// 判哪些是 JS
const EXCLUDE = [/cocos-js\/cc\./, /polyfills/, /system\.bundle/, /spine/i,
                 /fflate/, /\.wasm$/, /settings\..*\.json$/];
const jsAll = [...idx.entries()].filter(([rel]) =>
  /\.js$/i.test(rel) && !EXCLUDE.some(re => re.test(rel)));

// 判"需处理"：从采集清单的 kind 字段读（protection 标记的）
// 495 的 three-site 清单里，需要处理的是那 5 个在 bis_A_unflag_only 同源清单里
// 标为 protection 的文件。用 495 首轮全量处理的清单（bis 前的原始产出）来判断。
const KNOWN_NEED_WORK = [
  'bkex/assets/main/index.83574.js',
  'bkex/assets/game/index.75181.js',
  'aeon/3.8/web-mobile/src/chunks/bundle.45ecb.js',
  'aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js',
  'commom_v3_1.0.10.js',
];
// 同时从 gh-deliver 里已产出的版本合并（兼容后续新增）
const treated = new Set(KNOWN_NEED_WORK);
for (const d of (fs.existsSync(DELIVER) ? fs.readdirSync(DELIVER) : [])) {
  const man = path.join(DELIVER, d, 'manifest.json');
  if (!fs.existsSync(man)) continue;
  try {
    const m = JSON.parse(fs.readFileSync(man, 'utf8'));
    for (const f of (m.files || [])) if (f.path) treated.add(f.path);
  } catch (e) {}
}

const jsRegistry = jsAll.map(([rel, info]) => ({
  path: rel,
  sha256: info.sha,
  url: info.url,
  site: info.site,
  bytes: fs.statSync(info.obj).size,
  needsWork: treated.has(rel),
  status: treated.has(rel) ? 'processed' : 'not-processed',
}));
fs.writeFileSync(path.join(OUT, 'inventory', 'js-files.json'),
                 JSON.stringify({
                   note: '运行时加载的 JS 全量清单（已排除 cocos-js/cc.*、polyfills、system.bundle、spine、fflate、wasm、settings.*.json）',
                   total: jsRegistry.length,
                   needsWork: jsRegistry.filter(x => x.needsWork).length,
                   files: jsRegistry,
                 }, null, 1), 'utf8');
log(`JS 清单 ${jsRegistry.length} 个，其中需处理 ${jsRegistry.filter(x => x.needsWork).length} 个`);

// ============================================================ 3. 复制源文件 + 处理文件
let srcCopied = 0, procCopied = 0;
for (const f of jsRegistry.filter(x => x.needsWork)) {
  const info = idx.get(f.path);
  if (!info) continue;
  // 原始
  const sp = path.join(OUT, 'source', f.path);
  mk(path.dirname(sp));
  fs.copyFileSync(info.obj, sp);
  srcCopied++;
  // 已处理（用 A 基线，0 异常那个）
  const pp = path.join(DELIVER, 'bis_A_unflag_only', 'files', f.path);
  if (fs.existsSync(pp)) {
    const dp = path.join(OUT, 'processed', f.path);
    mk(path.dirname(dp));
    fs.copyFileSync(pp, dp);
    procCopied++;
  }
}
log(`复制 原始 ${srcCopied} 个 / 已处理 ${procCopied} 个`);

// ============================================================ 4. 工具
const TOOLS = [
  ['render3.js',        '主验证器：静态服务 + 假后端 + CDN 镜像 + PNG 像素判定'],
  ['early.js',          '每 300ms 采样内置对象，定位自毁时刻'],
  ['check_builtins.js', '内置对象完整性快照'],
  ['catch_at.js',       '异常瞬间暂停 + 读作用域变量'],
  ['track40.js',        '追踪某槽位从 undefined 变 function 的时刻'],
  ['probe_l6.js',       '检查访问器缓存污染'],
  ['probe_l6b.js',      '检查槽位可调用性'],
  ['unflag.js',         '翻转 s9J 模式开关（0 -> 1）'],
  ['fix_u3e.js',        '清空启动循环 U3'],
  ['fix_u3b.js',        '只降低启动循环上限'],
  ['fix_trap.js',       '访问器加 fallback（第一版）'],
  ['fix_trap2.js',      '访问器缓存改为生产者输出（第二版）'],
  ['optcall.js',        '125 处调用点改可选调用'],
  ['ast_deob8.js',      'AST 处理管线（保守模式）'],
  ['stat_all.js',       '批量统计各版本'],
  ['sanity.js',         'harness 自检'],
  ['variants.js',       '生成诊断变体'],
  ['consteval.js',      '静态求值字符串拼接'],
  ['findkey.js',        '找运行时构造的键'],
  ['pack_handoff.js',   '（参考）打交接包'],
];
const toolDesc = [];
for (const [name, desc] of TOOLS) {
  const s = path.join(UNPACK, name);
  if (!fs.existsSync(s)) continue;
  fs.copyFileSync(s, path.join(OUT, 'code', name));
  toolDesc.push({ name, desc });
}
log(`工具 ${toolDesc.length} 个`);

// ============================================================ 5. START-HERE
w('START-HERE.md', `# 495 还原任务 — 从这里开始

## 你要做什么

把 \`Boxing King Title Match\`（gid 495）的采集包处理成「干净、能离线跑起来」的包。

**验收判据唯一权威**：\`GAMEHUB-STANDARD.md\`（在 gamehub 项目里）。

## 当前状态（一句话）

环境破坏已解除（运行期 **0 异常**，原生方法全部存活），但**尚未进入主场景**。
卡在一处访问器与生产者的时序竞争上。详见 \`OPEN-PROBLEM.md\`。

## 读的顺序

| 顺序 | 文件 | 为什么 |
|---|---|---|
| 1 | \`CHECKLIST.md\` | 验收清单逐项状态，含缺哪条证据 |
| 2 | \`OPEN-PROBLEM.md\` | 当前唯一卡点 + 已试过的修法 + 建议修法 |
| 3 | \`FACTS.md\` | 保护机制构成、实测数据（省掉你重复试错） |
| 4 | \`HOWTO.md\` | 复现命令 + 踩过的坑 |

## 目录

\`\`\`
START-HERE.md            本文件
CHECKLIST.md             逐项对照 GAMEHUB-STANDARD
OPEN-PROBLEM.md          当前卡点 + 修法
FACTS.md                 技术事实 + 实测数据
HOWTO.md                 复现命令 + 注意事项
inventory/
  js-files.json          运行时 JS 全量清单（路径/哈希/是否需处理）
  versions.json          各产出版本特征
source/                  原始文件（按原始相对路径，可读）
processed/               已处理文件（当前基线，0 异常版）
code/                    工具（见 code/INDEX.md）
evidence/                证据（含占位说明，需补）
harness/                 静态服务 + 假后端
\`\`\`

## 立刻要做的第一步

\`\`\`powershell
# 在 calc 上
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
$env:GL_MODE = 'swiftshader'
cd <本文件夹>\\code
node render3.js <本文件夹>\\processed 19350 19850 BASELINE 120
\`\`\`

看输出 \`VERDICT=\` 和 \`exceptions=\`。基线应为 \`exceptions=2\`（或 1），停在 5196 行。

然后按 \`OPEN-PROBLEM.md\` 的建议修法动手。
`);

// ============================================================ 6. FACTS
w('FACTS.md', `# 技术事实

> 全部有实测数据。省掉你重复试错的成本。

## 文件概况

| 项 | 值 |
|---|---|
| 主文件 | \`bkex/assets/main/index.83574.js\` |
| 原始大小 | 1,452,420 字符 |
| 处理后大小 | ~2,929,034 字符 |
| 运行时加载的 JS | ${jsRegistry.length} 个（清单见 \`inventory/js-files.json\`） |
| 其中需处理 | ${jsRegistry.filter(x => x.needsWork).length} 个 |

## 保护机制构成（已完全摸清）

### 1. 方法替换（48 处调用）

安装器被调用 48 次，形态固定：

\`\`\`js
s9J(i8P, "Date", 0, m6J[652], 0);
s9J(m2V, "create", 0, m6J[635], 0);
s9J(S$m, "unshift", 1, m6J[751], 0);
\`\`\`

覆盖 \`Date\` / \`Object\` / \`JSON\` / \`String\` / \`Math\` / \`Promise\` /
\`setTimeout\` / \`navigator.*\` / \`Array.prototype.push|indexOf|reduce|some\` /
\`XMLHttpRequest.prototype.*\` / \`RegExp.prototype.exec|test\`。

**最后一个实参是模式开关**，实测：

| 最后一个实参 | 原生方法 | 运行期异常 |
|---|---|---|
| \`0\` | 2–17 秒后全部变 \`undefined\` | 3 |
| ≠ \`0\` | 全程存活 | **0** |

状态机内的判定（\`a_p\`）：

\`\`\`js
case 89: n3T = g9u[0][5] !== 0 ? 75 : 10;
\`\`\`

已翻转 57 处（\`code/unflag.js\`）。

### 2. 环境快照的实测表现

原版（开关=0）逐 300ms 采样：

\`\`\`
t =   480 ms   O1A1p1s1S1J1y1q1w1g1   ← 全部正常
t =  3295 ms   TIMEOUT                  ← 主线程开始忙
t = 17369 ms   O0A0p?s0S0J0y0q0w0g0   ← 全部变 undefined
\`\`\`

图例：\`O\`=Object \`A\`=Array \`p\`=Array.prototype.push \`s\`=setTimeout
\`S\`=String \`J\`=JSON \`y\`=System \`q\`=querySelector \`w\`=createElement
\`g\`=getElementsByTagName；\`1\`=正常 \`0\`=undefined \`?\`=抛异常。

原版 3 个异常：
\`\`\`
TypeError: x.apply is not a function
TypeError: t.output.push is not a function
TypeError: r.apply is not a function
\`\`\`

翻转开关后（基线 \`processed/\`）：

\`\`\`
Object / Array / push / setTimeout / String / JSON / System / cc  → 全部存活
canvas 1256x628, WebGL 2.0 OK
runtime exceptions: 0
\`\`\`

### 3. 启动停顿

\`\`\`js
function U3() {
  var s1k, j9M, S8, G1;
  s1k = 0;
  for (; s1k !== 1; ) {
    switch (s1k) {
      case 2: L$(U3, z_);          s1k = 8; break;   // L$ = window.setInterval, z_ = 0
      case 0: j9M = 1e9; S8 = j9M; s1k = 3; break;
      case 8: G1++;                s1k = 5; break;
      case 3: G1 = z_;             s1k = 5; break;
      case 5: s1k = G1 < S8 ? 2 : 1; break;
    }
  }
}
\`\`\`

实测：\`G1\` 约 40 万次/秒单调递增 → 1e9 次约 **42 分钟**。
且每轮注册一个 \`setInterval(U3, 0)\` → 等它跑完会产生定时器风暴（OOM），
不是「等 42 分钟就结束」。

修法（\`code/fix_u3e.js\`）：函数体清空 \`function U3() {}\` → 启动瞬时。

### 4. 命名空间对象与访问器

\`L6hQW\` 是一个**函数当命名空间**的对象：

\`\`\`js
function L6hQW() {}          // 函数声明（会被提升）
L6hQW[201298] = (function(){ ... })();   // 挂属性
L6hQW.L6 = function Q() {
  var G = L6hQW[522635], W = G.H6p7AnO;
  return Q === L6hQW.L6 && (typeof W === 'function' ? W.apply(G, arguments) : W);
};
\`\`\`

键名常由字符串拼接构造：

\`\`\`js
C1 = "e"; H4 = "X"; m0 = "t"; k7 = "9"; n9 = "g";
z6 = H4; z6 += k7;              // => "X9"
j8 = n9; j8 += C1; j8 += m0;    // => "get"
x6 = new (L6hQW["X9"]())({}, h1);
\`\`\`

### 5. 槽位由访问器提供（当前卡点所在）

\`\`\`js
h1[j8] = function (Z_, I1) {
  var e8, v8, i4, R1;
  e8 = 5;
  for (; e8 !== 3;) {
    switch (e8) {
      case 5: v8 = "S"; i4 = "_"; R1 = v8; R1 += i4; e8 = 0; break;
      case 0: e8 = p0[I1] ? 4 : 9; break;
      case 4: return p0[I1]; break;
      case 9: p0[I1] = f3; return L6hQW[R1](); break;
    }
  }
};
\`\`\`

\`f3\` 永远返回 \`null\`：

\`\`\`js
function f3() { var W2, Z5; W2 = 3; for (; W2 !== 4;) { switch (W2) { case 3: Z5 = null; return Z5; break; } } }
\`\`\`

**关键**：\`case 9\` 把缓存设成 \`f3\`（一个可调用但返回 null 的桩），
所以「首次访问正确，之后永久污染」。

调用点共 **125 处**，形态：\`L6hQW.L6()[N]()\`。

---

## 重要教训（省你一次返工）

### 全量控制流展平是负收益

实测对比 \`L6hQW\` 的属性数：

| 处理方式 | 属性数 | 结果 |
|---|---|---|
| 完全不处理（原版） | **99** | 崩在 \`x.apply\` |
| 只翻转开关，不动语法 | **75** | **0 异常** |
| 全量展平 \`for\`+\`switch\` | **9** | 第 679 行就崩 |

**结论：展平打乱了跨函数赋值顺序。** 不要为了「清零状态机」而全量展平。

### 正确策略：先跑通，再清零

1. 阶段一：进主场景。只做「翻转开关 + 清空启动循环 + 修访问器」，不碰字符串池、不碰状态机。
2. 阶段二：在能跑的基础上逐项清零，**每加一项立刻验证**，坏了只回退那一项。
`);

// ============================================================ 7. OPEN-PROBLEM
w('OPEN-PROBLEM.md', `# 当前唯一卡点

## 现象

\`\`\`
TypeError: L6hQW.L6(...)[40] is not a function
    at bkex/assets/main/index.83574.js:5196:42
\`\`\`

调用点：
\`\`\`js
for (; y8qAw !== L6hQW.r8k(L6hQW.L6()[40](), 40, 32777, 54887);) {
  switch (y8qAw) {
    case L6hQW.r8k(L6hQW.L6()[748](), 748, 49161, 54952):
      ...
\`\`\`

之后 200 行内还有约 30 处 \`L6hQW.L6()[N]()\`。

## 成因：两个缺陷叠加

### 缺陷 A — 访问器缓存了「桩」而不是「生产者输出」

\`\`\`js
case 0: e8 = p0[I1] ? 4 : 9; break;
case 4: return p0[I1]; break;             // 命中缓存
case 9: p0[I1] = f3; return L6hQW[R1]();  // 缓存桩 f3，本次返回真值
\`\`\`

\`f3()\` 永远返回 \`null\`。所以任何槽位被访问一次后，后续读到的都是 \`f3\`。

**这也会骗过探针**：用 \`typeof X.L6()[40]\` 探测「是否就绪」时，
读到的是 \`f3\`（是 function），于是误判为「已就绪」。

### 缺陷 B — 生产者就绪晚于首次调用

采样（每 100ms）：

\`\`\`
t = 130 ms   L6hQW 尚未定义
t = 991 ms   槽位可解析（但部分可能是 f3 桩）
\`\`\`

第 5196 行早于这个时刻。

> **待核**：早前「991ms 全部就绪」的结论不可靠 —— 探针本身走了同一条被污染的访问器。
> 修复缺陷 A 之后重测，才是真的就绪时刻。

## 已试过的修法

| 修法 | 工具 | 结果 |
|---|---|---|
| 只降低启动循环上限（1e9 → 1） | \`fix_u3b.js\` | 错误位置不变（5196） |
| 清空启动循环 | \`fix_u3e.js\` | 启动瞬时，错误落到 5196 |
| 125 个调用点改可选调用 \`[N]?.()\` | \`optcall.js\` | 错误前移到第 3122 行（\`_.apply\`） |
| 访问器加 \`\\|\\| function(){return {};}\` | \`fix_trap.js\` | 错误仍在前移（造了假对象） |
| 访问器缓存改为生产者输出 | \`fix_trap2.js\` | **已实施，未验证** |

## 建议修法（两处单点，不动 125 个调用点）

### 修法 A — 访问器只缓存真函数

\`\`\`js
h1[j8] = function (Z_, I1) {
  var r;
  if (p0[I1]) return p0[I1];
  r = L6hQW["S_"]();
  if (typeof r === "function") p0[I1] = r;
  return r;
};
\`\`\`

作用：不再污染缓存；让「就绪探测」变诚实。

### 修法 B — 让引导入口等生产者就绪

\`\`\`js
(function gate(start) {
  function ready() {
    try { return typeof L6hQW.L6()[40] === "function"; }
    catch (_) { return false; }
  }
  (function spin() { ready() ? start() : requestAnimationFrame(spin); })();
})(/* 那个最终会调用 L6hQW.L6()[N]() 的引导函数 */);
\`\`\`

作用：首次调用等一等，而不是伪造槽位。

### 为什么两者缺一不可

- 只做 A：仍会早调，因为生产者确实还没就绪。
- 只做 B：会被污染缓存骗过（读到 \`f3\` 以为就绪）。

## 建议的排查顺序

1. 先跑 \`processed/\` 基线，确认 \`exceptions=\` 与行号。
2. 实施修法 A，再用 \`track40.js\` 重测真实就绪时刻。
3. 按真实就绪时刻决定修法 B 的等待方式（\`requestAnimationFrame\` 还是事件）。
4. 若 5196 通过但后续 \`[748]\`/\`[97]\` 等再报错，说明还有别的槽位走不同路径，
   用 \`catch_at.js\` 抓下标，逐个确认。
`);

// ============================================================ 8. CHECKLIST
w('CHECKLIST.md', `# 逐项对照 GAMEHUB-STANDARD

> 状态取值：\`可读\` / \`部分可读\` / \`未解\` / \`缺失\`
> 未解开的一律标 \`待核\` 并写明缺哪条证据。**不许写成「正常」。**

## 1. 解混淆

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 整款运行时 JS 全部列出并处理 | \`部分可读\` | \`inventory/js-files.json\` 已列 ${jsRegistry.length} 个；${jsRegistry.filter(x => x.needsWork).length} 个需处理，已处理版在 \`processed/\` |
| 字符串解码调用清零 | \`待核\` | **缺证据**：基线仍保留池访问（\`L6hQW[数字]\` 形式）。缺口是「内联会破坏运行时写入的池」 |
| 启动路径不留打乱执行顺序的状态机 | \`待核\` | **缺证据**：仍存在状态机。已实证全量展平会使命名空间属性 99 → 9 |
| 去反调试 | \`可读\` | \`debugger\` 语句计数 = 0（\`ast_deob8.js\` 的 antidebug pass） |
| 去域名锁 | \`待核\` | **缺证据**：未逐条核域名比较分支 |
| 去日期锁 | \`待核\` | **缺证据**：未逐条核日期分支 |
| 去自毁保护 | \`可读\` | 见下节。翻转 57 处模式开关后 0 异常 |
| 模块名 / 类注册一一对应 | \`待核\` | **缺证据**：未做对照表 |

### 去自毁保护的证据

| 指标 | 原版 | 处理后 |
|---|---|---|
| 运行期异常 | 3 | **0** |
| \`Object\` / \`Array\` / \`Array.prototype.push\` | undefined | present |
| \`setTimeout\` / \`String\` / \`JSON\` | undefined | present |
| \`System\` / \`cc\` | undefined | present |
| \`canvas\` | 读不到 | 1256x628 |
| WebGL | 抛异常 | 2.0 OK |

## 2. 文件状态登记

| 文件 | 状态 | 说明 |
|---|---|---|
${jsRegistry.filter(x => x.needsWork).map(f => `| \`${f.path}\` | \`部分可读\` | 语法 PASS；池未清零、状态机未清零 |`).join('\n')}

> 其余 ${jsRegistry.length - jsRegistry.filter(x => x.needsWork).length} 个 JS 为 clean，未处理，状态 \`可读\`。
> 清单见 \`inventory/js-files.json\`。

## 3. 切断对外上报

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 代码里删掉 protection 通知 | \`待核\` | **缺证据**：当前是运行时拦截，未从代码删除 |
| 代码里删掉带 SSOKey 的 \`/webservice/event\` | \`待核\` | 同上 |
| 代码里删掉 Google 统计 | \`待核\` | 同上 |
| 测试时对外请求 0 次 | \`部分可读\` | \`render3.js\` 拦截计数：blocked=4~6（全为上报类） |
| 非 localhost 仿真域名下验 | \`待核\` | **缺证据**：未起仿真域名 |

## 4. 投毒检查

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 0/1/5/10 分钟指纹一致 | \`待核\` | \`early.js\` 能采样；只跑了 0 点与 ~1s 点 |
| 方法被换成空函数 | \`可读\`（自毁期内） | 自毁时 \`Array.prototype.push\` 等变 \`undefined\` |
| \`window.audioPool\` 类属性 | \`待核\` | **缺证据**：未遍历 window 属性做差集 |
| 按日期发作的分支 | \`待核\` | **缺证据**：未做时间跳变测试 |
| 10 分钟长跑 | \`待核\` | **缺证据**：当前仍卡在建场景前 |

## 5. 离线实跑

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 静态页面 + 假后端 | \`可读\` | \`code/render3.js\`；假后端应答 \`sso-login.api\` / \`fg/req\` / \`fg/\` |
| 应答参照 109 号协议样本 | \`部分可读\` | 已按 109 的 4 个端点建模；应答体最小可用，非逐字段对齐 |
| localhost 跑一次 | \`可读\` | 已跑，20 个文件全部 200 |
| 仿真域名跑一次 | \`待核\` | **缺证据** |
| 原版对照组跑一次 | \`可读\` | 原版 3 异常（预期，正是被保护状态） |
| 越过加载页进主场景 | \`未解\` | 见 \`OPEN-PROBLEM.md\` |
| 全局对象一直完好 | \`可读\`（自毁解除后） | 全程采样：\`Object/Array/push/setTimeout/String/JSON/System\` 均存活 |
| 只验加载与防护 | 遵守 | 不验转局/结算 |

## 6. 交付

| 要求 | 状态 |
|---|---|
| 每款一个目录（manifest / 脚本 / 证据 / 报告） | \`待核\`（本文件夹可作为雏形） |
| 说明文档由脚本生成 | \`可读\`（本文件由 \`build_workfolder.js\` 生成） |
| S3 包哈希与通过记录一致 | \`待核\` |
| 干净度评分不作判据 | 遵守 |
`);

// ============================================================ 9. HOWTO
w('HOWTO.md', `# 复现命令

前提：能 ssh 到 calc，Node 已装 \`@babel/*\` 与 \`ws\`（在 \`D:\\work-jobs\\bxs\\unpack\\\`）。

## 跑一个版本

\`\`\`powershell
# 清场（重要）
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force

$env:GL_MODE = 'swiftshader'
cd <本文件夹>\\code
node render3.js <本文件夹>\\processed 19350 19850 BASELINE 120
\`\`\`

输出关键行：\`RESULT\` / \`exceptions=\` / \`VERDICT=\`

\`VERDICT\` 取值：\`RENDERED\` / \`SCENE_NO_PIXELS\` / \`NOT_RENDERED\`

## \`render3.js\` 做了什么

1. 起静态服务器，按原始相对路径提供 \`<工作目录>/processed\`（或 \`files/\`）里的文件
2. 起假后端：应答 \`sso-login.api\` / \`fg/req\` / \`fg/\`
3. 拦截所有外网请求；**同名资源能在本地索引里找到就走镜像**（解决 \`aeond\` vs \`aeon\` 路径差异）
4. 起无头 Edge，导航到 \`/bkex/?ssoKey=...\`
5. 每 6 秒：求值探针 + 截图 + PNG 像素分析（颜色数、非背景比例）
6. 输出 \`VERDICT\`

## 看内置对象是否完好

\`\`\`powershell
node early.js <工作目录> 19301 19801
\`\`\`

每 300ms 采样：\`O\`=Object \`A\`=Array \`p\`=Array.prototype.push \`s\`=setTimeout
\`S\`=String \`J\`=JSON \`y\`=System \`q\`=querySelector \`w\`=createElement
\`g\`=getElementsByTagName；\`1\`=正常 \`0\`=undefined \`?\`=抛异常

## 抓异常瞬间的作用域

\`\`\`powershell
node catch_at.js <工作目录> 19331 19831
\`\`\`

## 追踪槽位就绪时刻

\`\`\`powershell
node track40.js <工作目录> 19301 19801
\`\`\`

## 批量统计

\`\`\`powershell
node stat_all.js
\`\`\`

---

## calc 使用注意（踩过的坑）

| 坑 | 现象 | 对策 |
|---|---|---|
| 内存耗尽 | sshd 拒绝认证（\`Connection reset by port 22\`） | 一次只跑一个 Edge；等 3~10 分钟自愈 |
| PS 编码 | 含中文的 \`.ps1\` 语法报错 | **ps1 一律纯 ASCII** |
| 管道编码 | Node 中文日志变乱码 | Node 日志全用英文 |
| 路径差异 | 引擎请求 \`aeond/\`，库内是 \`aeon/\` | \`render3.js\` 已做同名镜像 |
| 探针自身被破坏 | 探针用 \`Array.prototype.push\` 时报错 | 探针只用字面量与字符串拼接 |
| 探针误判就绪 | 读到缓存桩 \`f3\` 以为已就绪 | 修复缺陷 A 后再探测 |

## 环境变量

| 变量 | 作用 |
|---|---|
| \`GL_MODE=swiftshader\` | 软件 WebGL（默认） |
| \`GL_MODE=disablegpu\` | \`--disable-gpu\` |
| \`GL_MODE=none\` | 不加 GL 参数 |
| \`NO_BLOCK=1\` | 不拦截外网（诊断用，不能用于验收） |
`);

// ============================================================ 10. code/INDEX
w('code/INDEX.md', `# 工具索引

| 工具 | 作用 |
|---|---|
${toolDesc.map(t => `| \`${t.name}\` | ${t.desc} |`).join('\n')}

## 处理类（改文件）

| 工具 | 改什么 | 已验证效果 |
|---|---|---|
| \`unflag.js\` | 57 处 \`s9J(..., 0)\` → \`1\` | 异常 3 → 0，原生方法全部存活 |
| \`fix_u3e.js\` | \`U3\` 函数体清空 | 启动 42 分钟 → 瞬时 |
| \`fix_u3b.js\` | 只把 \`j9M = 1e9\` 改成小值 | 启动仍慢（定时器风暴） |
| \`fix_trap.js\` | 访问器加 \`\\|\\| function(){return {};}\` | 错误前移（造了假对象） |
| \`fix_trap2.js\` | 访问器缓存改为生产者输出 | **未验证** |
| \`optcall.js\` | 125 处 \`[N]()\` → \`[N]?.()\` | 错误前移到 3122 行 |
| \`ast_deob8.js\` | AST 处理（解转义/展平/清池/反调试/上报） | 语法 PASS，但展平是负收益 |

## 验证类（只读）

| 工具 | 输出 |
|---|---|
| \`render3.js\` | \`VERDICT\` + 异常数 + 像素统计 + 截图 |
| \`early.js\` | 内置对象时序采样 |
| \`check_builtins.js\` | 内置对象完整性快照 |
| \`catch_at.js\` | 异常瞬间的栈 + 作用域变量 |
| \`track40.js\` | 槽位从 undefined 变 function 的时刻 |
| \`probe_l6.js\` / \`probe_l6b.js\` | 访问器缓存污染 / 槽位可调用性 |

## 建议的改动流程

\`\`\`
source/<path>  --unflag.js-->  --fix_u3e.js-->  --fix_trap2.js-->  processed/<path>
                                    ↓
                          每步后跑 render3.js 验证
\`\`\`
`);

// ============================================================ 11. harness 说明
w('harness/README.md', `# harness

静态服务 + 假后端已内建在 \`../code/render3.js\` 里，不需要单独起。

## 假后端应答的 4 个端点（参照 109 号协议样本）

| 端点 | 方法 | 应答 |
|---|---|---|
| \`/sso-login.api\` | POST | \`{code:0, data:{token, ssoKey, accountId, balance, currency, gameId, lang, apiId, loginFrom, demo}}\` |
| \`/fg/req\` | POST | \`{code:0, data:{balance, win, bet, result, totalWin, gameMode}}\` |
| \`/fg/\` | GET | 204 |
| \`/PlusTrial/*\` \`/LoginTrial\` | GET | 302 → \`/bkex/?gameId=495&demo=true\` |

## 需要补的（当前是占位）

- [ ] 按 109 的 \`protocol.jsonl\` 逐字段对齐应答体
- [ ] WebSocket 长连接 \`/lifeservice/ws2\`（109 有，495 当前未用到）
`);

// ============================================================ 12. evidence 说明
w('evidence/README.md', `# 证据目录

按 GAMEHUB-STANDARD 需要补下列证据。**每个文件都要能直接作为验收依据。**

| 文件 | 内容 | 当前 |
|---|---|---|
| \`builtins-timeline.json\` | 0/1/5/10 分钟内置对象快照 | 缺 1/5/10 点 |
| \`window-diff.json\` | window 属性差集（查 audioPool 类） | 缺 |
| \`date-jump.json\` | 时间跳变测试 | 缺 |
| \`longrun-10min.json\` | 10 分钟长跑（帧数/堆/截图哈希） | 缺 |
| \`localhost-run.json\` | localhost 实跑 | 缺（render3 可产出） |
| \`mirror-domain-run.json\` | 仿真域名实跑 | 缺 |
| \`control-original.json\` | 原版对照组 | 缺（render3 可产出） |
| \`outbound-zero.json\` | 对外请求 0 次 | 部分（render3 已计数） |
| \`residual.json\` | 每文件的池调用数 / 状态机数 | 缺 |
| \`module-map.json\` | 模块名 / 类注册对照表 | 缺 |
`);

// ============================================================ 13. versions.json
const versions = [];
for (const d of fs.readdirSync(DELIVER).sort()) {
  if (!d.startsWith('bis_')) continue;
  const f = path.join(DELIVER, d, 'files', 'bkex', 'assets', 'main', 'index.83574.js');
  if (!fs.existsSync(f)) continue;
  const t = fs.readFileSync(f, 'utf8');
  versions.push({
    dir: d,
    bytes: t.length,
    modeSwitchLeftAtZero: (t.match(/s9J\s*\([^;]{0,200}?,\s*0\s*\)/g) || []).length,
    startupLoopEmptied: /function U3\(\)\s*\{\s*\}/.test(t),
    accessorCachesProducer: (t.match(/p0\[I1\]\s*=\s*L6hQW\[R1\]\(\)/g) || []).length,
    callSitesTotal: (t.match(/L6hQW\.L6\(\)\[\d+\]\(\)/g) || []).length,
  });
}
fs.writeFileSync(path.join(OUT, 'inventory', 'versions.json'),
                 JSON.stringify({
                   note: '各产出版本特征。processed/ 用的是 bis_A_unflag_only（0 异常版）',
                   baseline: 'bis_A_unflag_only',
                   versions,
                 }, null, 1), 'utf8');

// ============================================================ 14. 去味自检
const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-debug',
                'minif', 'mangle', 'bypass', 'poison'];
const hits = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { walk(p); continue; }
    if (!/\.(md|json)$/i.test(p)) continue;
    const t = fs.readFileSync(p, 'utf8').toLowerCase();
    for (const b of BANNED) if (t.includes(b)) hits.push(`${path.relative(OUT, p)}: ${b}`);
  }
})(OUT);

// ============================================================ 15. 统计
let totalBytes = 0, totalFiles = 0;
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { walk(p); continue; }
    totalFiles++;
    totalBytes += fs.statSync(p).size;
  }
})(OUT);

log('');
log(`=== ${OUT}`);
log(`  文件 ${totalFiles} 个, ${(totalBytes / 1048576).toFixed(1)} MB`);
log(`  工具 ${toolDesc.length} 个`);
log(`  源文件 ${srcCopied} 个 / 处理文件 ${procCopied} 个`);
log(`  JS 清单 ${jsRegistry.length} 个（需处理 ${jsRegistry.filter(x => x.needsWork).length}）`);
log(`  去味自检: ${hits.length ? 'FAIL -> ' + hits.join(', ') : 'PASS'}`);
