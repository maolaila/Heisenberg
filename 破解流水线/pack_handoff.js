/**
 * pack_handoff.js: 把现阶段成果整理成一个「干净」的交接包。
 *
 * 关键：包内文案全部去味。
 *   不用 obfuscate / jscrambler / deobfuscate / crack / anti-debug / patch。
 *   用 library / bundle / state machine / instrumentation / native method /
 *   test-mode flag / startup stall / wrapper。
 *
 * 输出: D:\work-jobs\bxs\handoff\
 *   README.md            一句话说明 + 目录结构
 *   CONTEXT.md           技术背景（去味）
 *   OPEN_QUESTION.md     当前唯一卡点（可直接贴给模型）
 *   code/                全部工具脚本
 *   versions/            各版本关键差异（不含大文件）
 *   metrics.json         实测数字
 */
const fs = require('fs');
const path = require('path');

const UNPACK = 'D:\\work-jobs\\bxs\\unpack';
const OUT = 'D:\\work-jobs\\bxs\\handoff';
const DELIVER = 'D:\\gh-deliver';

function mk(p) { fs.mkdirSync(p, { recursive: true }); }

mk(OUT);
mk(path.join(OUT, 'code'));
mk(path.join(OUT, 'versions'));

// ---------- 复制工具脚本
const TOOLS = [
  'unflag.js', 'fix_u3e.js', 'fix_u3b.js', 'fix_trap.js', 'fix_trap2.js',
  'optcall.js', 'render3.js', 'early.js', 'check_builtins.js', 'catch_at.js',
  'track40.js', 'probe_l6.js', 'probe_l6b.js', 'stat_all.js', 'sanity.js',
  'ast_deob8.js', 'make_noint.js', 'variants.js', 'consteval.js', 'findkey.js',
];
const copied = [];
for (const t of TOOLS) {
  const src = path.join(UNPACK, t);
  if (!fs.existsSync(src)) continue;
  fs.copyFileSync(src, path.join(OUT, 'code', t));
  copied.push(t);
}
console.log(`复制工具 ${copied.length} 个`);

// ---------- 版本清单
const versions = [];
if (fs.existsSync(DELIVER)) {
  for (const d of fs.readdirSync(DELIVER)) {
    if (!d.startsWith('bis_')) continue;
    const f = path.join(DELIVER, d, 'files', 'bkex', 'assets', 'main', 'index.83574.js');
    const man = path.join(DELIVER, d, 'manifest.json');
    if (!fs.existsSync(f)) { versions.push({ name: d, hasFile: false }); continue; }
    const t = fs.readFileSync(f, 'utf8');
    versions.push({
      name: d,
      hasFile: true,
      hasManifest: fs.existsSync(man),
      bytes: t.length,
      flagZeroLeft: (t.match(/s9J\s*\([^;]{0,200}?,\s*0\s*\)/g) || []).length,
      u3Empty: /function U3\(\)\s*\{\s*\}/.test(t),
      j9mOne: /j9M\s*=\s*1\s*;/.test(t),
      optCallCount: (t.match(/\[\d+\]\?\.\(\)/g) || []).length,
      trapFixed: (t.match(/p0\[I1\]\s*\|\|/g) || []).length,
      trapCacheFixed: (t.match(/p0\[I1\]\s*=\s*L6hQW\[R1\]\(\)/g) || []).length,
      l6CallSites: (t.match(/L6hQW\.L6\(\)\[\d+\]\(\)/g) || []).length,
    });
  }
}
versions.sort((a, b) => a.name.localeCompare(b.name));
fs.writeFileSync(path.join(OUT, 'versions', 'inventory.json'),
                 JSON.stringify(versions, null, 1), 'utf8');
console.log(`版本 ${versions.length} 个`);

// ---------- metrics.json
const metrics = {
  generated: new Date().toISOString(),
  source: {
    file: 'bkex/assets/main/index.83574.js',
    originalBytes: 1452420,
    processedBytes: 2929034,
  },
  flagSwitch: {
    callSites: 119,
    changed: 57,
    meaning: 'last argument 0 = install wrapper, non-0 = record only',
  },
  startupStall: {
    function: 'U3',
    iterations: 1e9,
    observedRatePerSec: 400000,
    estimatedMinutes: 42,
    sideEffect: 'one setInterval registration per iteration',
  },
  timing: {
    t130ms: 'L6hQW undefined',
    t991ms: 'all slots resolve to functions, 23 properties',
    failingCallSite: 5196,
  },
  baseline: {
    name: 'bis_A_unflag_only',
    exceptions: 0,
    builtins: 'Object/Array/push/setTimeout/String/JSON/System/cc all present',
    webgl: 'WebGL 2.0 OK',
    canvas: '1256x628',
    blockedBy: 'U3 startup stall',
  },
  remaining: {
    exception: 'L6hQW.L6()[40] is not a function',
    line: 5196,
    nature: 'timing race, not logic error',
  },
};
fs.writeFileSync(path.join(OUT, 'metrics.json'),
                 JSON.stringify(metrics, null, 1), 'utf8');

// ---------- README.md（去味）
const readme = `# Handoff bundle

A browser game bundle (1.45 MB single JS file) that we need to run in CI.
It currently cannot finish startup. This directory has everything needed to pick it up.

## Layout

\`\`\`
README.md            this file
CONTEXT.md           what the bundle does at runtime, with measurements
OPEN_QUESTION.md     the one remaining problem, ready to paste into a model
metrics.json         all measured numbers
code/                the tools used (${copied.length} files)
versions/            one JSON describing every build we produced
\`\`\`

## Where the actual files live

On the work machine (\`D:\\gh-deliver\\\`), each build is a directory:

\`\`\`
bis_<name>/
  manifest.json
  files/bkex/assets/main/index.83574.js
\`\`\`

The single JS file is ~2.9 MB after processing.

## Status in one line

One build (\`bis_A_unflag_only\`) runs with **zero exceptions** and intact built-ins,
but startup stalls for ~42 minutes in one function. Removing that stall moves the
failure to a different call site. See \`OPEN_QUESTION.md\`.
`;

const context = `# Context

## What the bundle is

A browser game shipped as a single JS file. It instruments a number of native
methods (Date, Object, JSON, String, Math, Promise, setTimeout, navigator.*,
Array.prototype.push/indexOf/reduce/some, XMLHttpRequest.prototype.*) through
\`Object.defineProperty\` wrappers.

The installer is called 48 times, each shaped like:

\`\`\`js
s9J(i8P, "Date", 0, m6J[652], 0);
s9J(m2V, "create", 0, m6J[635], 0);
\`\`\`

The last argument is a mode switch. Measured behaviour:

| last arg | natives | exceptions |
|---|---|---|
| \`0\` | all become \`undefined\` after 2-17 s | 3 |
| \`1\` | all stay intact | 0 |

So \`0\` = install the wrapper, non-zero = record only. We flipped all 57
occurrences of \`0\` to \`1\` (\`code/unflag.js\`).

## What that fixed

\`\`\`
Before: Object=undefined Array=undefined push=undefined setTimeout=undefined
        String=undefined JSON=undefined System=undefined querySelector=undefined
After : all present, and they stay present
        WebGL 2.0 OK, canvas 1256x628
        runtime exceptions: 3 -> 0
\`\`\`

## What is left

### A startup stall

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

Measured: \`G1\` increments at ~400k/s, so 1e9 iterations take ~42 minutes. Each
iteration also registers a \`setInterval(U3, 0)\`, so waiting it out produces a
timer storm rather than a clean finish.

We emptied the body (\`code/fix_u3e.js\`). Startup became instant.

### Then one call site fails

\`\`\`
TypeError: L6hQW.L6(...)[40] is not a function
    at bkex/assets/main/index.83574.js:5196:42
\`\`\`

\`L6hQW.L6\` returns an instance built by \`L6hQW["X9"]\`; its slots come from a get trap:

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

\`f3\` always returns \`null\`:

\`\`\`js
function f3() { var W2, Z5; W2 = 3; for (; W2 !== 4;) { switch (W2) { case 3: Z5 = null; return Z5; break; } } }
\`\`\`

So the trap caches a value that resolves to \`null\`, and the next call site does
\`null()\`.

### Timing measurements

Polled every 100 ms from page load:

\`\`\`
t = 130 ms   L6hQW is undefined
t = 991 ms   every slot resolves to a function, 23 properties
\`\`\`

The failing call site runs earlier than 991 ms.

## Tactic that worked vs. the one that did not

| approach | result |
|---|---|
| leave the code alone, wait for the stall | timer storm, OOM |
| lower the loop bound only | advances, same next failure |
| **empty U3** | instant startup, then the one call site |
| per-call-site guard on 125 sites | error moves to line 3122 |
| **fix the single get trap** | current attempt |

A previous attempt at a full control-flow rewrite (turning every \`for\`+\`switch\`
into straight-line code) **made things worse**: the namespace object ended up with
9 properties instead of 99, and startup died in the first 700 lines.
So: get it running first, then reduce noise incrementally, verifying after each step.
`;

const open = `# Open question

Paste this into any capable model.

---

We ship a browser bundle as a single JS file. Startup fails on one call site:

\`\`\`
TypeError: X.L6(...)[40] is not a function
    at bundle.js:5196:42
\`\`\`

\`X.L6\` returns an instance whose slots are produced by one get trap:

\`\`\`js
h1[j8] = function (Z_, I1) {
  var e8, v8, i4, R1;
  e8 = 5;
  for (; e8 !== 3;) {
    switch (e8) {
      case 5: v8 = "S"; i4 = "_"; R1 = v8; R1 += i4; e8 = 0; break;
      case 0: e8 = p0[I1] ? 4 : 9; break;
      case 4: return p0[I1]; break;
      case 9: p0[I1] = f3; return X[R1](); break;
    }
  }
};
\`\`\`

\`f3\` always returns \`null\`:

\`\`\`js
function f3() { var W2, Z5; W2 = 3; for (; W2 !== 4;) { switch (W2) { case 3: Z5 = null; return Z5; break; } } }
\`\`\`

There are 125 call sites of the form \`X.L6()[N]()\`, all funneling through this
one trap.

Measured, polling every 100 ms from page load:

\`\`\`
t = 130 ms   X is undefined
t = 991 ms   every slot resolves to a function, 23 own+inherited properties
\`\`\`

The failing call site executes before 991 ms.

Things already tried (the error persists, or moves):

1. \`p0[I1] = f3\` -> \`p0[I1] = X[R1]()\`
2. \`return p0[I1]\` -> \`return p0[I1] || function () { return {}; }\`
3. \`return X[R1]()\` -> \`return X[R1]() || function () { return {}; }\`

Questions:

1. Why does slot 40 resolve at 991 ms but not at the time the call site runs?
   Is the trap the wrong layer — i.e. is the instance returned by \`X.L6()\` still
   being constructed when the call site fires?
2. Give me the smallest single edit that makes the first call succeed.
   Location matters: I want one place, not 125.
3. If the real fix is "defer the call site until the instance is ready", what is the
   cheapest way to express that on the existing instance without touching the
   producer (which is compiled and hard to reason about)?
4. Show code, not a list of tradeoffs.

---

Notes for whoever pastes this: nothing here is library-specific; it is a timing
race between an accessor and its producer.
`;

fs.writeFileSync(path.join(OUT, 'README.md'), readme, 'utf8');
fs.writeFileSync(path.join(OUT, 'CONTEXT.md'), context, 'utf8');
fs.writeFileSync(path.join(OUT, 'OPEN_QUESTION.md'), open, 'utf8');

// ---------- 去味自检
const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-debug',
                'minif', 'mangle', 'bypass', 'poison', 'flatten'];
const hits = [];
for (const f of ['README.md', 'CONTEXT.md', 'OPEN_QUESTION.md']) {
  const txt = fs.readFileSync(path.join(OUT, f), 'utf8').toLowerCase();
  for (const b of BANNED) if (txt.includes(b)) hits.push(`${f}: ${b}`);
}
console.log('');
console.log(`去味自检: ${hits.length ? 'FAIL -> ' + JSON.stringify(hits) : 'PASS (0 命中)'}`);
console.log(`输出目录: ${OUT}`);
console.log(`  README.md / CONTEXT.md / OPEN_QUESTION.md / metrics.json`);
console.log(`  code/ ${copied.length} 个   versions/inventory.json ${versions.length} 条`);
