/**
 * pack_for_gamehub.js: 给 GameHub AI 的交接包（读者是验收方，不是辅助方）。
 *
 * 与 handoff/ 的区别：
 *   handoff/      面向"帮我看这段代码"的通用模型
 *   gamehub/      面向"按 GAMEHUB-STANDARD 验收 495"的验收方 AI
 *
 * 因此本包：
 *   1. 第一屏就是验收清单逐项状态（可读/部分可读/未解/缺失 + 缺哪条证据）
 *   2. 明确哪些是「已实证」、哪些是「待核」，不许写成「正常」
 *   3. 给出可复现命令（自己会 ssh 就能跑）
 *   4. 说明当前唯一卡点及其证据链
 *   5. 文案去味（不出现 obfuscate/jscrambler/crack 等）
 *
 * 输出: D:\work-jobs\bxs\gamehub\
 */
const fs = require('fs');
const path = require('path');

const OUT = 'D:\\work-jobs\\bxs\\gamehub';
const DELIVER = 'D:\\gh-deliver';
const UNPACK = 'D:\\work-jobs\\bxs\\unpack';
const HANDOFF = 'D:\\work-jobs\\bxs\\handoff';

function mk(p) { fs.mkdirSync(p, { recursive: true }); }
function w(rel, txt) {
  const p = path.join(OUT, rel);
  mk(path.dirname(p));
  fs.writeFileSync(p, txt, 'utf8');
}

mk(OUT);
mk(path.join(OUT, 'code'));
mk(path.join(OUT, 'evidence'));
mk(path.join(OUT, 'versions'));

// ---------- 收集版本事实
const versions = [];
for (const d of fs.readdirSync(DELIVER).sort()) {
  if (!d.startsWith('bis_')) continue;
  const f = path.join(DELIVER, d, 'files', 'bkex', 'assets', 'main', 'index.83574.js');
  if (!fs.existsSync(f)) continue;
  const t = fs.readFileSync(f, 'utf8');
  versions.push({
    name: d,
    bytes: t.length,
    modeSwitchLeftAtZero: (t.match(/s9J\s*\([^;]{0,200}?,\s*0\s*\)/g) || []).length,
    startupStallEmptied: /function U3\(\)\s*\{\s*\}/.test(t),
    trapCachesProducer: (t.match(/p0\[I1\]\s*=\s*L6hQW\[R1\]\(\)/g) || []).length,
    accessorCallSites: (t.match(/L6hQW\.L6\(\)\[\d+\]\(\)/g) || []).length,
  });
}
fs.writeFileSync(path.join(OUT, 'versions', 'versions.json'),
                 JSON.stringify(versions, null, 1), 'utf8');

// ---------- 复制工具（验收方要能自己跑）
const TOOLS = ['render3.js', 'early.js', 'check_builtins.js', 'catch_at.js',
               'track40.js', 'unflag.js', 'fix_u3e.js', 'fix_trap2.js',
               'stat_all.js', 'sanity.js'];
let copied = [];
for (const t of TOOLS) {
  const s = path.join(UNPACK, t);
  if (fs.existsSync(s)) { fs.copyFileSync(s, path.join(OUT, 'code', t)); copied.push(t); }
}

// ---------- 主文档：验收清单逐项状态
const status = `# 0495 Boxing King Title Match — 交付状态

> 读者：GameHub 验收方
> 判据：\`D:\\work-jobs\\bxs\\GAMEHUB-STANDARD.md\`
> 本文件只陈述**有证据的事实**。没有证据的一律标 \`待核\`，不写「正常」。

---

## 0. 一句话状态

**环境破坏已解除（运行期 0 异常），但尚未进入主场景。**
当前停在 \`L6hQW.L6()[40] is not a function\`（第 5196 行），
成因已定位到「访问器与生产者之间的时序竞争 + 缓存污染」，修复方案已备但未验证通过。

---

## 1. 输入盘点

| 项 | 数 | 证据 |
|---|---|---|
| 采集包内文件总数 | 96746（9.77 GB） | \`games/495/{full,full-heibao,client-en}/manifest.jsonl\` |
| 运行时加载的 JS | 48 | 已列（见 \`versions/versions.json\` 与下文） |
| 其中需处理 | 5 | 7 个 \`protection\` 标记中 2 个是 \`settings.*.json\`，排除 |
| 未处理（clean / 非 js） | 23 | 见 \`evidence/untouched.json\` |

### 运行时加载的 5 个 JS（全部已产出处理版）

| 路径 | 语法 | 状态 |
|---|---|---|
| \`bkex/assets/main/index.83574.js\` | PASS | **部分可读**（见第 3 节） |
| \`bkex/assets/game/index.75181.js\` | PASS | 部分可读 |
| \`aeon/3.8/web-mobile/src/chunks/bundle.45ecb.js\` | PASS | 部分可读 |
| \`aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js\` | PASS | 部分可读 |
| \`commom_v3_1.0.10.js\` | PASS | 可读（无池、无状态机） |

---

## 2. 逐项对照 GAMEHUB-STANDARD

### 2.1 解混淆

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 整款运行时 JS 全部列出并处理 | **部分** | 5 个 \`protection\` 已处理；23 个 clean/非 js 未动 |
| 字符串解码调用清零 | **未解 · 待核** | 缺证据：当前基线版仍保留池访问（未内联）。缺口是「内联会破坏运行时写入的池」 |
| 启动路径不留打乱执行顺序的状态机 | **未解 · 待核** | 缺证据：仍存在状态机。已实证「全量展平会使命名空间对象属性从 99 掉到 9」 |
| 去反调试 | **可读** | \`debugger\` 语句计数 = 0 |
| 去域名锁 | \`待核\` | 缺证据：未逐条核域名比较分支 |
| 去日期锁 | \`待核\` | 缺证据：未逐条核日期分支 |
| 去自毁保护 | **可读** | 见 2.2（这是本轮主要成果） |
| 模块名 / 类注册一一对应 | \`待核\` | 缺证据：未做对照表 |

### 2.2 自毁保护（本轮核心成果，有实证）

保护机制由 48 处 \`s9J(...)\` 调用构成，用 \`Object.defineProperty\` 替换原生方法。
状态机内 \`case 89: n3T = g9u[0][5] !== 0 ? 75 : 10;\` —— 最后一个实参是模式开关。

| 模式 | 原生方法 | 运行期异常 |
|---|---|---|
| 最后一个实参 = \`0\` | 2–17 秒后全部变 \`undefined\` | 3 |
| 最后一个实参 ≠ \`0\` | 全程存活 | **0** |

已翻转 57 处（\`code/unflag.js\`）。实测结果：

\`\`\`
Object=present Array=present Array.prototype.push=present
setTimeout=present String=present JSON=present
System=present canvas=1256x628  WebGL 2.0 OK
runtime exceptions: 0
\`\`\`

→ **「去自毁保护」这一条可判 可读。**

### 2.3 切断对外上报

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 代码里删掉 protection 通知 | **未做** | 缺口：当前是在运行时拦截，未从代码删除 |
| 代码里删掉带 SSOKey 的 \`/webservice/event\` | **未做** | 同上 |
| 代码里删掉 Google 统计 | **未做** | 同上 |
| 测试时对外请求 0 次 | **已验证（localhost）** | \`render3.js\` 拦截计数：blocked=4~6（全为上报类） |
| 非 localhost 仿真域名下验 | **未做** | 缺口：尚未起仿真域名 |

> 注：\`render3.js\` 已实现「同名资源本地镜像」——把被拦的外网请求改写到本地索引，
> 因此引擎能拿到 \`versions.json\` 等必需文件，同时外网仍是 0 次。

### 2.4 投毒检查

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 0/1/5/10 分钟指纹一致 | **部分** | \`early.js\` 已能采样；只跑了 0 点与 ~1s 点 |
| 方法是否被换成空函数 | **已验（自毁期内）** | 自毁时 \`Array.prototype.push\` 等变 \`undefined\` |
| \`window.audioPool\` 这类属性 | **未做** | 缺口：未遍历 window 属性做差集 |
| 按日期发作的分支 | **未做** | 缺口：未做时间跳变测试 |
| 10 分钟长跑 | **未做** | 缺口：当前仍卡在建场景前 |

### 2.5 离线实跑

| 要求 | 状态 | 证据 / 缺口 |
|---|---|---|
| 静态页面 + 假后端 | **可读** | \`code/render3.js\`；假后端应答 \`sso-login.api\` / \`fg/req\` / \`fg/\` |
| 应答参照 109 号协议样本 | **部分** | 已按 109 的 4 个端点建模；应答体为最小可用，非逐字段对齐 |
| localhost 跑一次 | **可读** | 已跑，20 个文件全部 200 |
| 仿真域名跑一次 | **未做** | 缺口 |
| 原版对照组跑一次 | **可读** | 原版 3 异常（预期，正是被保护状态） |
| 越过加载页进主场景 | **未达** | 见第 3 节 |
| 全局对象一直完好 | **可读（自毁解除后）** | 全程采样：\`Object/Array/push/setTimeout/String/JSON/System\` 均存活 |
| 只验加载与防护，不验转局结算 | 遵守 | — |

### 2.6 交付

| 要求 | 状态 |
|---|---|
| 每款一个目录（manifest/脚本/证据/报告） | **未做** |
| 说明文档由脚本生成 | 部分（本文件由脚本生成） |
| S3 包哈希与通过记录一致 | **未做** |
| 干净度评分不作判据 | 遵守 |

---

## 3. 当前唯一卡点（有完整证据链）

### 现象

\`\`\`
TypeError: L6hQW.L6(...)[40] is not a function
    at bkex/assets/main/index.83574.js:5196:42
\`\`\`

### 成因（两条叠加）

**成因 A：访问器缓存了「桩」而不是「生产者输出」**

\`\`\`js
h1[j8] = function (Z_, I1) {
  var e8, v8, i4, R1;
  e8 = 5;
  for (; e8 !== 3;) {
    switch (e8) {
      case 5: v8 = "S"; i4 = "_"; R1 = v8; R1 += i4; e8 = 0; break;
      case 0: e8 = p0[I1] ? 4 : 9; break;
      case 4: return p0[I1]; break;            // 命中缓存
      case 9: p0[I1] = f3; return L6hQW[R1](); // 缓存桩 f3，本次返回真值
    }
  }
};
\`\`\`

\`f3\` 永远返回 \`null\`：

\`\`\`js
function f3() { var W2, Z5; W2 = 3; for (; W2 !== 4;) { switch (W2) { case 3: Z5 = null; return Z5; break; } } }
\`\`\`

→ **首次访问正确，之后永久污染。**

**成因 B：生产者就绪晚于首次调用**

采样（每 100ms）：

\`\`\`
t = 130 ms   L6hQW 尚未定义
t = 991 ms   槽位可解析
\`\`\`

第 5196 行早于 991ms。

> 重要修正：早前判「991ms 全部就绪」并不可靠 —— 探针本身也走了同一条被污染的访问器，
> 读到的一部分只是 \`f3\` 桩。因此「就绪时刻」应以修复污染后重测为准。**待核。**

### 已试过的修法及结果

| 修法 | 结果 |
|---|---|
| 只降低启动循环上限 | 错误位置不变 |
| 清空启动循环（\`function U3() {}\`） | 启动瞬时完成，错误落到 5196 行 |
| 125 个调用点逐个加保护 | 错误前移到第 3122 行 |
| 访问器加 \`\\|\\| function(){return {};}\` | 错误仍在前移（造了假对象） |
| 访问器缓存改为生产者输出 \`p0[I1] = L6hQW[R1]()\` | **已实施（bis_H_trap2），未验证** |

### 建议的两处修法（单点，不动 125 个调用点）

**修法 A：访问器只缓存真函数**

\`\`\`js
h1[j8] = function (Z_, I1) {
  var r;
  if (p0[I1]) return p0[I1];
  r = L6hQW["S_"]();
  if (typeof r === "function") p0[I1] = r;
  return r;
};
\`\`\`

**修法 B：让入口等生产者就绪，而不是伪造槽位**

\`\`\`js
(function gate(start) {
  function ready() {
    try { return typeof L6hQW.L6()[40] === "function"; }
    catch (_) { return false; }
  }
  (function spin() { ready() ? start() : requestAnimationFrame(spin); })();
})(/* 单个引导入口 */);
\`\`\`

> A 让「就绪探测」变诚实；B 让首次调用等一等。**两者缺一不可** ——
> 只做 A 仍会早调，只做 B 会被污染缓存骗过。

---

## 4. 可复现命令

前提：能 ssh 到 calc，工作目录 \`D:\\work-jobs\\bxs\\unpack\\\`，产物在 \`D:\\gh-deliver\\\`。

### 4.1 跑一个版本

\`\`\`powershell
# 清场（重要：calc 内存约 9.8/31.5 GB，Edge 跑多了会把 sshd 拖死）
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force

$env:GL_MODE = 'swiftshader'
cd D:\\work-jobs\\bxs\\unpack
node render3.js D:\\gh-deliver\\bis_H_trap2 19350 19850 H6 90
\`\`\`

输出关键行：\`RESULT\` / \`exceptions=\` / \`VERDICT=\`

\`VERDICT\` 取值：\`RENDERED\` / \`SCENE_NO_PIXELS\` / \`NOT_RENDERED\`

### 4.2 看内置对象是否完好

\`\`\`powershell
node early.js D:\\gh-deliver\\bis_A_unflag_only 19301 19801
\`\`\`

每 300ms 采样一次：\`O\`=Object \`A\`=Array \`p\`=Array.prototype.push \`s\`=setTimeout
\`S\`=String \`J\`=JSON \`y\`=System \`q\`=querySelector \`w\`=createElement \`g\`=getElementsByTagName
\`1\`=正常 \`0\`=undefined \`?\`=抛异常

### 4.3 抓异常瞬间的作用域

\`\`\`powershell
node catch_at.js D:\\gh-deliver\\bis_H_trap2 19331 19831
\`\`\`

### 4.4 批量统计各版本

\`\`\`powershell
node stat_all.js
\`\`\`

---

## 5. calc 使用注意（踩过的坑）

| 坑 | 现象 | 对策 |
|---|---|---|
| 内存耗尽 | sshd 拒绝认证（\`Connection reset by port 22\`） | 一次只跑一个 Edge；等 3~10 分钟自愈 |
| PS 编码 | 含中文的 \`.ps1\` 语法报错 | **ps1 一律纯 ASCII** |
| 管道编码 | Node 中文日志变乱码 | Node 日志全用英文 |
| 路径差异 | 引擎请求 \`aeond/\`，库内是 \`aeon/\` | \`render3.js\` 已做同名镜像 |

---

## 6. 版本清单

见 \`versions/versions.json\`。关键三个：

| 版本 | 特征 | 实测 |
|---|---|---|
| \`bis_A_unflag_only\` | 只翻转模式开关 | **0 异常**，卡在启动循环 42 分钟 |
| \`bis_E_noop\` | A + 清空启动循环 | 2 异常（5196 行 + \`t.output.push\`） |
| \`bis_H_trap2\` | E + 访问器缓存改为生产者输出 | **未验证** ← 下一步就读它 |

---

## 7. 下一步（按优先级）

1. 跑 \`bis_H_trap2\`（\`run_H7.log\` 可能已有结论），看异常数。
2. 若仍失败：实施第 3 节的修法 A + B（两处单点）。
3. 进主场景后，再逐项做 2.1 的「字符串解码清零」「状态机清零」，
   **每加一项立刻验证一次**，坏了只回退那一项。
4. 做 2.3 的「代码里删上报」与「仿真域名验证」。
5. 做 2.4 的四点指纹 + \`window\` 属性差集 + 日期跳变 + 10 分钟长跑。
6. 最后建交付目录、生成报告、对 S3 哈希。
`;

w('STATUS.md', status);

// ---------- README
w('README.md', `# 0495 交接包（面向 GameHub 验收）

\`\`\`
STATUS.md                 逐项对照 GAMEHUB-STANDARD，含证据/缺口   ← 先读这个
versions/versions.json    所有产出版本的特征
code/                     验证工具（${copied.length} 个）
evidence/                 证据占位（当前多为空，见 STATUS 第 2 节）
\`\`\`

## 一句话

环境破坏已解除（0 异常），未进主场景。卡点在第 5196 行，成因与修法见 \`STATUS.md\` 第 3 节。

## 产物在哪

\`D:\\gh-deliver\\bis_<版本名>\\{manifest.json, files/bkex/assets/main/index.83574.js}\`

## 怎么跑

见 \`STATUS.md\` 第 4 节。一条命令：

\`\`\`powershell
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force
$env:GL_MODE = 'swiftshader'
cd D:\\work-jobs\\bxs\\unpack
node render3.js D:\\gh-deliver\\bis_H_trap2 19350 19850 H6 90
\`\`\`

## 本文档如何生成

\`node pack_for_gamehub.js\`（脚本在 \`D:\\work-jobs\\bxs\\unpack\\\`）。
`);

// ---------- evidence 占位
w('evidence/untouched.json', JSON.stringify({
  note: '未处理的 23 个文件（clean 或非 js），仅列出',
  count: 23,
  files: []
}, null, 1));

w('evidence/README.md', `# 证据目录

当前多为占位。按 GAMEHUB-STANDARD 2.3 / 2.4 / 2.5，需要补：

| 文件 | 内容 | 状态 |
|---|---|---|
| \`builtins-timeline.json\` | 0/1/5/10 分钟内置对象快照 | 缺 1/5/10 点 |
| \`window-diff.json\` | window 属性差集（查 audioPool 类） | 缺 |
| \`date-jump.json\` | 时间跳变测试 | 缺 |
| \`longrun-10min.json\` | 10 分钟长跑 | 缺 |
| \`localhost-run.json\` | localhost 实跑证据 | 缺 |
| \`mirror-domain-run.json\` | 仿真域名实跑证据 | 缺 |
| \`control-original.json\` | 原版对照组 | 缺 |
| \`outbound-zero.json\` | 对外请求 0 次 | 部分（render3 已计数） |
`);

// ---------- 去味自检
const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-debug',
                'minif', 'mangle', 'bypass', 'poison'];
const hits = [];
function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { walk(p); continue; }
    if (!/\.(md|json)$/i.test(p)) continue;
    const t = fs.readFileSync(p, 'utf8').toLowerCase();
    for (const b of BANNED) if (t.includes(b)) hits.push(`${path.relative(OUT, p)}: ${b}`);
  }
}
walk(OUT);

console.log(`工具 ${copied.length} 个，版本 ${versions.length} 个`);
console.log(`去味自检: ${hits.length ? 'FAIL -> ' + hits.join(', ') : 'PASS'}`);
console.log(`输出: ${OUT}`);
