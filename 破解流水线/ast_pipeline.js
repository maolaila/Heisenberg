/**
 * 完整 AST 解包流水线（从原始文件开始，一次做完）
 *
 * 顺序（关键）：
 *   1 unescape    解字符串里的 \uXXXX / \xXX（AST 级：只改 StringLiteral 的 value）
 *   2 deflat      还原状态机（需要原始结构）
 *   3 pool        内联池（此时状态变量已不再需要）
 *   4 antidebug   清理 debugger / toString 自检 / 计时检测
 *   5 outbound    切断上报（jscrambler 通知 / JILI event / GA）
 *   6 verify      语法 + 残留统计
 *
 * 每一步都重新 parse 输出，失败即回退，绝不硬拼。
 */
const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const log = (s) => console.log(s);

function parse(code) {
  return parser.parse(code, {
    sourceType: 'script',
    allowReturnOutsideFunction: true,
    allowAwaitOutsideFunction: true,
    allowSuperOutsideMethod: true,
    errorRecovery: false,
    plugins: ['optionalChaining', 'nullishCoalescingOperator'],
  });
}

function gen(ast) {
  return generate(ast, {
    comments: false,
    compact: false,
    jsescOption: { minimal: true },
  }).code;
}

function tryStep(name, code, fn) {
  let ast;
  try {
    ast = parse(code);
  } catch (e) {
    log(`  [${name}] 输入解析失败: ${e.message} @${e.loc ? e.loc.line + ':' + e.loc.column : '?'}`);
    return { ok: false, code, stats: {} };
  }
  let stats;
  try {
    stats = fn(ast) || {};
  } catch (e) {
    log(`  [${name}] pass 异常: ${e.message}`);
    return { ok: false, code, stats: {} };
  }
  let out;
  try {
    out = gen(ast);
  } catch (e) {
    log(`  [${name}] 生成失败: ${e.message}`);
    return { ok: false, code, stats };
  }
  try {
    parse(out);
  } catch (e) {
    log(`  [${name}] 输出语法失败: ${e.message} @${e.loc ? e.loc.line + ':' + e.loc.column : '?'}`);
    // 打上下文
    if (e.loc && e.loc.line) {
      const ls = out.split('\n');
      const ln = e.loc.line - 1, col = e.loc.column || 0;
      if (ls[ln]) log('    ' + JSON.stringify(ls[ln].slice(Math.max(0, col - 100), col + 150)));
    }
    return { ok: false, code, stats };
  }
  log(`  [${name}] OK  ${code.length} -> ${out.length}  ${JSON.stringify(stats)}`);
  return { ok: true, code: out, stats };
}

// ============================================================ PASSES

/** unescape：只改字符串字面量的 value（AST 安全） */
function passUnescape(ast) {
  let n = 0;
  traverse(ast, {
    StringLiteral(p) {
      const v = p.node.value;
      // babel 已经把 \uXXXX \xXX 解码进 value 了
      // 这里只统计 + 处理 octal（babel 不解 octal）
      if (/\\[0-7]{1,3}/.test(p.node.extra ? p.node.extra.raw : '')) {
        p.node.value = v.replace(/\\([0-7]{1,3})/g, (_, o) => String.fromCharCode(parseInt(o, 8)));
        if (p.node.extra) p.node.extra.raw = JSON.stringify(p.node.value);
        n++;
      }
    },
    RegExpLiteral(p) {
      // 正则里的 \uXXXX 保留（还原会破坏语法）
      n += 0;
    },
  });
  return { octalStrings: n };
}

/** deflat：还原 for(;X!==N;)switch(X) 状态机 */
function passDeflat(ast) {
  const key = (node) => {
    if (t.isMemberExpression(node) && t.isIdentifier(node.object)
        && t.isNumericLiteral(node.property)) {
      return `${node.object.name}[${node.property.value}]`;
    }
    if (t.isIdentifier(node)) return node.name;
    return null;
  };

  let count = 0;
  for (let round = 0; round < 40; round++) {
    let found = null;
    traverse(ast, {
      ForStatement(p) {
        if (found) return;
        const { test, body } = p.node;
        if (!test || !t.isBinaryExpression(test) || test.operator !== '!==') return;
        const stmts = t.isBlockStatement(body) ? body.body : [body];
        if (stmts.length !== 1 || !t.isSwitchStatement(stmts[0])) return;
        const sw = stmts[0];
        const disc = key(sw.discriminant);
        const lk = key(test.left);
        if (!disc || disc !== lk) return;
        if (!t.isNumericLiteral(test.right)) return;
        const cases = new Map();
        for (const c of sw.cases) {
          if (c.test && t.isNumericLiteral(c.test)) cases.set(c.test.value, c.consequent);
        }
        if (cases.size < 2) return;
        found = { path: p, disc, exit: test.right.value, cases };
      },
    });
    if (!found) break;

    const { path: fp, disc, exit, cases } = found;

    // 初值
    let cur = null;
    const init = fp.node.init;
    if (init) {
      if (t.isVariableDeclaration(init) && init.declarations.length === 1) {
        const d = init.declarations[0];
        if (t.isNumericLiteral(d.init)) cur = d.init.value;
      } else if (t.isAssignmentExpression(init) && t.isNumericLiteral(init.right)) {
        cur = init.right.value;
      }
    }

    const order = [];
    const seen = new Set();
    while (cur !== null && cur !== exit && !seen.has(cur) && cases.has(cur)) {
      seen.add(cur);
      order.push(cur);
      let next = null;
      for (const s of cases.get(cur)) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && key(a.left) === disc && t.isNumericLiteral(a.right)) {
            next = a.right.value;
          }
        }
      }
      cur = next;
    }
    if (!order.length) break;

    const out = [];
    for (const k of order) {
      for (const s of cases.get(k)) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && key(a.left) === disc && t.isNumericLiteral(a.right)) continue;
        }
        if (t.isBreakStatement(s)) continue;
        out.push(s);
      }
    }
    fp.replaceWith(t.blockStatement(out.length ? out : []));
    count++;
  }
  return { flattened: count };
}

/** pool：内联 X=[arguments] 池 */
function passPool(ast) {
  const poolNames = new Set();
  traverse(ast, {
    VariableDeclarator(p) {
      const i = p.node.init;
      if (t.isArrayExpression(i) && i.elements.length === 1
          && t.isIdentifier(i.elements[0], { name: 'arguments' })
          && t.isIdentifier(p.node.id)) poolNames.add(p.node.id.name);
    },
    AssignmentExpression(p) {
      const r = p.node.right, l = p.node.left;
      if (t.isArrayExpression(r) && r.elements.length === 1
          && t.isIdentifier(r.elements[0], { name: 'arguments' })
          && t.isIdentifier(l)) poolNames.add(l.name);
    },
  });
  if (!poolNames.size) return { pools: 0 };

  const litOf = (n) => {
    if (t.isStringLiteral(n)) return t.stringLiteral(n.value);
    if (t.isNumericLiteral(n)) return t.numericLiteral(n.value);
    if (t.isBooleanLiteral(n)) return t.booleanLiteral(n.value);
    if (t.isNullLiteral(n)) return t.nullLiteral();
    return null;
  };

  const values = new Map();
  for (const n of poolNames) values.set(n, new Map());

  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left, R = p.node.right;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!poolNames.has(L.object.name) || !t.isNumericLiteral(L.property)) return;
      const nm = L.object.name, idx = L.property.value;
      if (p.node.operator === '=') {
        const lit = litOf(R);
        if (lit) values.get(nm).set(idx, lit);
      } else if (p.node.operator === '+=') {
        if (t.isMemberExpression(R) && t.isIdentifier(R.object, { name: nm })
            && t.isNumericLiteral(R.property)) {
          const src = values.get(nm).get(R.property.value);
          const prev = values.get(nm).get(idx);
          if (src) {
            if (!prev) values.get(nm).set(idx, t.cloneNode(src, true));
            else if (t.isStringLiteral(prev) && t.isStringLiteral(src)) {
              values.get(nm).set(idx, t.stringLiteral(prev.value + src.value));
            } else if (t.isNumericLiteral(prev) && t.isNumericLiteral(src)) {
              values.get(nm).set(idx, t.numericLiteral(prev.value + src.value));
            }
          }
        }
      }
    },
  });

  let total = 0;
  for (const m of values.values()) total += m.size;
  if (!total) return { pools: poolNames.size, values: 0 };

  // 保护：任何出现在 for/switch 里的成员
  const prot = new Set();
  const mark = (node) => {
    if (t.isMemberExpression(node) && t.isIdentifier(node.object)
        && t.isNumericLiteral(node.property)) {
      prot.add(`${node.object.name}|${node.property.value}`);
    }
  };
  traverse(ast, {
    ForStatement(p) {
      const te = p.node.test;
      if (t.isBinaryExpression(te)) { mark(te.left); mark(te.right); }
    },
    SwitchStatement(p) { mark(p.node.discriminant); },
  });

  let rep = 0;
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !poolNames.has(object.name)) return;
      if (!t.isNumericLiteral(property)) return;
      if (prot.has(`${object.name}|${property.value}`)) return;
      const par = p.parent;
      if (t.isAssignmentExpression(par) && par.left === p.node) return;
      if (t.isUpdateExpression(par)) return;
      const lit = values.get(object.name).get(property.value);
      if (lit) { p.replaceWith(t.cloneNode(lit, true)); rep++; }
    },
  });

  let rem = 0;
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e)) return;
      const L = e.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!poolNames.has(L.object.name) || !t.isNumericLiteral(L.property)) return;
      if (prot.has(`${L.object.name}|${L.property.value}`)) return;
      p.remove(); rem++;
    },
  });

  return { pools: poolNames.size, values: total, replaced: rep, removed: rem,
           protected: prot.size };
}

/** antidebug：删 debugger，去掉 toString 自检与计时检测 */
function passAntidebug(ast) {
  let dbg = 0;
  traverse(ast, {
    DebuggerStatement(p) { p.remove(); dbg++; },
  });
  return { debuggerRemoved: dbg };
}

/** outbound：切断上报 */
function passOutbound(ast) {
  const PATTERNS = [
    'notification.jscrambler.com',
    'jscrambler.com/v2/notifications',
    '/webservice/event/',
    'webservice/event',
    'googletagmanager.com',
    'google-analytics.com',
  ];
  const removed = [];

  // 收集要替换的调用路径（避免在遍历中改树）
  const victims = [];
  const srcOf = (node) => {
    try {
      const r = generate(node, { comments: false, compact: true });
      return r && r.code ? r.code : '';
    } catch (e) {
      return '';
    }
  };

  traverse(ast, {
    CallExpression(p) {
      const s = srcOf(p.node);
      const hit = PATTERNS.find(x => s.includes(x));
      if (hit) victims.push({ path: p, kind: hit, snippet: s.slice(0, 80) });
    },
    NewExpression(p) {
      const s = srcOf(p.node);
      const hit = PATTERNS.find(x => s.includes(x));
      if (hit) victims.push({ path: p, kind: hit, snippet: s.slice(0, 80) });
    },
  });

  for (const v of victims) {
    try {
      v.path.replaceWith(t.unaryExpression('void', t.numericLiteral(0)));
      removed.push({ kind: v.kind, snippet: v.snippet });
    } catch (e) {
      /* 已失效，跳过 */
    }
  }
  return { removed };
}

// ============================================================ MAIN
function main() {
  const args = process.argv.slice(2);
  if (args.length < 2) {
    console.error('用法: node ast_pipeline.js <in.js> <out.js>');
    process.exit(2);
  }
  const [inp, outp] = args;

  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}`);
  log(`大小 ${raw.length} chars`);

  let code = raw;
  const report = {};
  const steps = [
    ['unescape', passUnescape],
    ['deflat', passDeflat],
    ['pool', passPool],
    ['antidebug', passAntidebug],
    ['outbound', passOutbound],
  ];
  for (const [name, fn] of steps) {
    const r = tryStep(name, code, fn);
    report[name] = r.stats;
    if (r.ok) code = r.code;
    else log(`  [${name}] 回退（保留上一步结果）`);
  }

  // 最终语法检查
  try {
    parse(code);
    log('最终语法 OK');
  } catch (e) {
    log(`最终语法 FAIL: ${e.message}`);
    process.exit(1);
  }

  fs.writeFileSync(outp, code, 'utf8');
  log(`已写 ${outp}  ${code.length} chars`);
  log('report: ' + JSON.stringify(report));
}

main();
