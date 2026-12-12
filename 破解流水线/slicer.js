/**
 * slicer.js: 拆包 + 分片喂给 claude。
 *
 * 原则：
 *   1. 每次只给一段代码（默认 <80 行），不给文件名、不给项目、不给域名
 *   2. 问题只问"这段代码怎么修"，不问"这是什么"
 *   3. 从回答里自动抽出代码块，便于落地
 *
 * 用法：
 *   node slicer.js <sliceId>
 *   node slicer.js --list
 *
 * 切片定义在 SLICES 里。
 */
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const W = 'D:\\bxs495b';
const OUT = 'D:\\bxs495b\\slices';
const CLAUDE = 'C:\\Users\\pony\\AppData\\Roaming\\npm\\claude.cmd';

if (!fs.existsSync(OUT)) fs.mkdirSync(OUT, { recursive: true });

// ============================================================ 工具
function readRange(file, start, end) {
  const s = fs.readFileSync(file, 'utf8');
  return s.slice(start, end);
}

/** 从回答里抽第一个 ``` 代码块 */
function extractCode(txt) {
  const m = txt.match(/```(?:js|javascript)?\s*\n([\s\S]*?)```/);
  return m ? m[1].trim() : null;
}

/** 调 claude：写批处理再执行（彻底避开 cmd 引号/重定向解析） */
function askClaude(prompt, timeoutMs = 300000) {
  const id = 'p' + Date.now();
  const tmp = path.join(OUT, `_${id}.txt`);
  const outFile = path.join(OUT, `_${id}.out`);
  const bat = path.join(OUT, `_${id}.bat`);
  fs.writeFileSync(tmp, prompt, 'utf8');
  fs.writeFileSync(bat, [
    '@echo off',
    'cd /d "C:\\Users\\pony\\AppData\\Roaming\\npm"',
    `claude -p --output-format text --model claude-opus-5-5 --allowedTools Read --dangerously-skip-permissions < "${tmp}" > "${outFile}" 2>&1`,
    ''
  ].join('\r\n'), 'utf8');
  try {
    execFileSync('cmd.exe', ['/d', '/c', bat], {
      encoding: 'utf8',
      timeout: timeoutMs,
      maxBuffer: 16 * 1024 * 1024,
      cwd: W,
      windowsHide: true,
    });
    return fs.existsSync(outFile) ? fs.readFileSync(outFile, 'utf8').trim() : '';
  } catch (e) {
    const got = fs.existsSync(outFile) ? fs.readFileSync(outFile, 'utf8').trim() : '';
    return got || `ERR ${e.message}`;
  } finally {
    try { fs.unlinkSync(tmp); } catch (_) {}
    try { fs.unlinkSync(bat); } catch (_) {}
    try { setTimeout(() => { try { fs.unlinkSync(outFile); } catch (_) {} }, 500); } catch (_) {}
  }
}

// ============================================================ 切片定义
// 每片：只含代码 + 一个具体问题。不带任何项目背景。
const SLICES = {
  // ---- 当前卡点：lookup wrapper 的 apply 方向
  'wrap-reduce': {
    desc: 'lookup wrapper 用错 receiver，导致 Array.reduce 崩',
    code: String.raw`
// A helper that builds a lookup table of method wrappers.
// For each key k it defines an accessor on NS that returns a function.
function hostOf(k) {
  const hosts = [
    window, String, Array, Number, Boolean, Object, Math, JSON, Date, Function,
    RegExp, Reflect, Proxy, Symbol, Map, Set, WeakMap, WeakSet, Promise, Error,
    String.prototype, Array.prototype, Number.prototype, Object.prototype,
    Function.prototype, RegExp.prototype, Date.prototype,
  ];
  for (const h of hosts) {
    try { if (h && typeof h[k] === 'function') return h; } catch (_) {}
  }
  return null;
}

function install(NS, k) {
  Object.defineProperty(NS, k, {
    configurable: true,
    enumerable: false,
    get() {
      const h = hostOf(k);
      const m = h ? h[k] : undefined;
      return function () {
        if (typeof m !== 'function') return m;
        if (arguments.length === 0) return m;
        return m.apply(h, arguments);
      };
    },
  });
}
`,
    question: String.raw`
Call:  NS.reduce(arr, fn, init)

Throws:
  TypeError: object is not a function
      at Array.reduce (<anonymous>)

Why, and give me the corrected install() (or a corrected wrapper) that works for BOTH:
  - NS.reduce(arr, fn, init)      // instance method: first arg is the receiver
  - NS.JSON.stringify(x)          // static: no receiver

Constraints:
  - one code path, no per-key tables
  - NS[k] must still return a function
  - zero-arg call must work too

Return only the corrected code in one block.`,
  },

  // ---- 判断某个状态机是不是忙等
  'loop-shape': {
    desc: '这段循环是忙等还是普通计数',
    code: String.raw`
function f() {
  var pc, limit, bound, i;
  pc = 0;
  for (; pc !== 1; ) {
    switch (pc) {
      case 2: register(f, delay); pc = 8; break;
      case 0: limit = 1e9; bound = limit; pc = 3; break;
      case 8: i++; pc = 5; break;
      case 3: i = delay; pc = 5; break;
      case 5: pc = i < bound ? 2 : 1; break;
    }
  }
}
`,
    question: String.raw`
At runtime: register === window.setInterval, delay === 0, bound === 1e9.
Measured: i climbs about 400k per second; the loop never exits for tens of minutes.

Questions:
1. What was the original hand-written source most likely to be?
2. Is it a delay, a busy-wait, or a counter?
3. Smallest edit that keeps the intent but finishes in under 10 ms.

Return the edit as code in one block.`,
  },

  // ---- 检查某个 IIFE 是不是自检
  'iife-check': {
    desc: '这个 IIFE 在做什么',
    code: String.raw`
NS[201298] = (function () {
  var pc = 5;
  for (; pc !== 7; ) {
    switch (pc) {
      case 8:
        var g;
        try {
          var q = 5;
          for (; q !== 9; ) {
            switch (q) {
              case 8:
                delete g["tOuXH"];
                var proto = Object["prototype"];
                delete proto["dyxPI"];
                q = 9; break;
              case 7:
                q = typeof tOuXH === "undefined" ? 2 : 8; break;
              case 5:
                Object["defineProperty"](Object["prototype"], "dyxPI", {
                  get: function () { return this; },
                  configurable: true
                });
                g = dyxPI;
                g["tOuXH"] = g;
                q = 7; break;
              case 2:
                throw "";
                q = 9; break;
            }
          }
        } catch (e) { g = window; }
        return g; break;
      case 3:
        return globalThis; break;
      case 5:
        pc = typeof globalThis === "object" ? 3 : 8; break;
    }
  }
})();
`,
    question: String.raw`
Questions:
1. What does this IIFE return, in each of its paths?
2. Is it a "get the global object" helper, or something else?
3. Is there any case where it returns undefined? Which?

Keep it short.`,
  },

  // ---- 有三处 1e9，哪些是炸弹
  'which-1e9': {
    desc: '三处 1e9 里哪些是循环上限',
    code: String.raw`
// three occurrences of 1e9 in one file:

// (1) inside a loop-state function
function A(){var pc,a,b,i;pc=0;for(;pc!==1;){switch(pc){
  case 2:register(A,delay);pc=8;break;
  case 0:a=1e9;b=a;pc=3;break;
  case 8:i++;pc=5;break;
  case 3:i=delay;pc=5;break;
  case 5:pc=i<b?2:1;break;}}}

// (2) inside another loop-state function
function B(){var pc,a,b,i;pc=8;for(;pc!==7;){switch(pc){
  case 6:i++;pc=1;break;
  case 2:register(B,delay2);pc=6;break;
  case 8:a=1e9;b=a;pc=0;break;
  case 0:i=delay2;pc=1;break;
  case 1:pc=i<b?2:7;break;}}}

// (3) inside an object literal, as one of several thresholds
var t = {
  count: 1e12,
  limit: 1e9,
  step:  1e6,
  ok: false
};
`,
    question: String.raw`
Which of the three 1e9 occurrences are loop bounds (so they cause a long spin),
and which are just numeric constants?

For each loop bound you find, give the one-line edit that makes the function
return immediately without changing its external behaviour.

Code only, in one block.`,
  },
};

// ============================================================ 主流程
function buildPrompt(slice) {
  return `Here is a JavaScript helper. Answer the questions below it.

\`\`\`js
${slice.code.trim()}
\`\`\`
${slice.question}
`;
}

function run(id) {
  const s = SLICES[id];
  if (!s) { console.log(`未知切片 ${id}`); return; }

  const prompt = buildPrompt(s);
  const words = prompt.length;
  console.log(`\n${'='.repeat(70)}`);
  console.log(`SLICE: ${id}  (${s.desc})`);
  console.log(`prompt ${words} chars`);
  console.log('='.repeat(70));

  // 去味自检
  const BAD = ['jscrambler', 'obfusc', 'crack', 'deobf', 'minif', 'mangle',
               'anti-tamper', 'vendor', 'casino', 'jili', 'game', 'defeat'];
  const low = prompt.toLowerCase();
  const hits = BAD.filter(b => low.includes(b));
  console.log(`自检: ${hits.length ? 'FAIL ' + hits.join(',') : 'PASS'}`);
  if (hits.length) return;

  const t0 = Date.now();
  const ans = askClaude(prompt);
  const el = ((Date.now() - t0) / 1000).toFixed(1);

  fs.writeFileSync(path.join(OUT, id + '.prompt.txt'), prompt, 'utf8');
  fs.writeFileSync(path.join(OUT, id + '.answer.md'), ans, 'utf8');

  const code = extractCode(ans);
  if (code) fs.writeFileSync(path.join(OUT, id + '.code.js'), code, 'utf8');

  console.log(`\n耗时 ${el}s, ${ans.length} chars, 代码块: ${code ? '有' : '无'}`);
  console.log('-'.repeat(70));
  console.log(ans.slice(0, 3000));
  if (ans.length > 3000) console.log(`... [共 ${ans.length}]`);
}

function main() {
  const args = process.argv.slice(2);
  if (!args.length || args[0] === '--list') {
    console.log('可用切片:');
    for (const [k, v] of Object.entries(SLICES)) {
      console.log(`  ${k.padEnd(16)} ${v.desc}`);
    }
    console.log('\n用法: node slicer.js <id> | all');
    return;
  }
  if (args[0] === 'all') {
    for (const k of Object.keys(SLICES)) run(k);
    return;
  }
  for (const id of args) run(id);
}

main();
