/**
 * AST 解包 v5 —— 修正 v4 的两个致命缺陷
 *
 * v4 的错误（已实测）：
 *   1. tryStep 内部重新 parse，poolsInfo 的 binding 属于旧 AST，
 *      导致 resolvePool 全部返回 null -> inline replaced=0。
 *   2. 顺序错（先 flatten），转移表达式里还是 p4[5]=p4[3]，数值解不出，
 *      skipped_conditional=1897，绝大多数状态机没展平。
 *
 * v5 的正确做法：
 *   - 全程共享同一棵 AST；只在需要"试错"时把生成结果 parse 一遍当校验，
 *     校验失败就回滚到该步之前的 AST 快照。
 *   - 顺序：inline(跳过容器槽/赋值目标) -> flatten -> cleanup(按残留计数)
 *   - 容器槽（X[n]={} / function / 表达式）永不内联、永不删除。
 *   - cleanup 只删"残留读取=0 且 RHS 无副作用"的赋值。
 */
const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const log = (...a) => console.log(...a);

function parse(code) {
  return parser.parse(code, {
    sourceType: 'script',
    allowReturnOutsideFunction: true,
    allowAwaitOutsideFunction: true,
    allowSuperOutsideMethod: true,
    errorRecovery: false,
    plugins: ['optionalChaining', 'nullishCoalescingOperator', 'objectRestSpread'],
  });
}

function gen(ast, compact) {
  return generate(ast, {
    comments: false,
    compact: !!compact,
    jsescOption: { minimal: true },
  }).code;
}

function validate(code) {
  try { parse(code); return null; } catch (e) { return e; }
}

// ---------------------------------------------------------------- 池分析
const isArgsArray = (n) => t.isArrayExpression(n) && n.elements.length === 1
  && t.isIdentifier(n.elements[0], { name: 'arguments' });

const OP = (n) =>
  t.isObjectExpression(n) || t.isArrayExpression(n) || t.isFunctionExpression(n)
  || t.isArrowFunctionExpression(n) || t.isClassExpression(n) || t.isNewExpression(n)
  || t.isCallExpression(n) || t.isIdentifier(n) || t.isMemberExpression(n)
  || t.isTemplateLiteral(n) || t.isUnaryExpression(n) || t.isBinaryExpression(n)
  || t.isConditionalExpression(n) || t.isLogicalExpression(n)
  || t.isThisExpression(n) || t.isSequenceExpression(n) || t.isRegExpLiteral(n)
  || t.isTaggedTemplateExpression(n) || t.isAwaitExpression(n);

function analyze(ast) {
  const pools = [];
  const byBinding = new Map();
  const byName = new Map();   // 兜底：无 binding 时按名（限顶层）

  const mk = (name, path) => {
    const binding = path.scope.getBinding(name);
    const p = { name, binding, values: new Map(), containers: new Set(),
                assigns: [], declNode: path.node, declPath: path };
    pools.push(p);
    if (binding) byBinding.set(binding, p);
    else byName.set(name, p);
    return p;
  };

  traverse(ast, {
    VariableDeclarator(p) {
      if (t.isIdentifier(p.node.id) && isArgsArray(p.node.init)) mk(p.node.id.name, p);
    },
    AssignmentExpression(p) {
      if (t.isIdentifier(p.node.left) && isArgsArray(p.node.right)) mk(p.node.left.name, p);
    },
  });
  if (!pools.length) return { pools, byBinding, byName };

  const resolve = (path, name) => {
    const b = path.scope.getBinding(name);
    if (b && byBinding.has(b)) return byBinding.get(b);
    if (byName.has(name)) return byName.get(name);
    // 最后兜底：binding 存在但是池绑定（跨 AST 快照不可能，这里仅防御）
    return null;
  };

  const litOf = (n) => {
    if (t.isStringLiteral(n)) return t.stringLiteral(n.value);
    if (t.isNumericLiteral(n)) return t.numericLiteral(n.value);
    if (t.isBooleanLiteral(n)) return t.booleanLiteral(n.value);
    if (t.isNullLiteral(n)) return t.nullLiteral();
    return null;
  };

  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!t.isNumericLiteral(L.property)) return;
      const pool = resolve(p, L.object.name);
      if (!pool) return;
      pool.assigns.push({ idx: L.property.value, op: p.node.operator,
                          right: p.node.right, path: p });
    },
  });

  // 首轮：字面量/容器
  for (const pool of pools) {
    for (const a of pool.assigns) {
      if (a.op === '=') {
        const lit = litOf(a.right);
        if (lit) pool.values.set(a.idx, lit);
        else if (OP(a.right)) pool.containers.add(a.idx);
      } else if (a.op !== '+=') {
        pool.containers.add(a.idx);
      }
    }
  }

  // 多轮：+ / += 常量折叠
  const fold = (pool, e) => {
    if (t.isStringLiteral(e)) return t.stringLiteral(e.value);
    if (t.isNumericLiteral(e)) return t.numericLiteral(e.value);
    if (t.isBinaryExpression(e) && e.operator === '+') {
      const l = fold(pool, e.left), r = fold(pool, e.right);
      if (!l || !r) return null;
      return concat(l, r);
    }
    if (t.isMemberExpression(e) && t.isIdentifier(e.object)
        && e.object.name === pool.name && t.isNumericLiteral(e.property)) {
      const v = pool.values.get(e.property.value);
      return v ? t.cloneNode(v, true) : null;
    }
    return null;
  };
  const concat = (a, b) => {
    if (t.isStringLiteral(a) && t.isStringLiteral(b)) return t.stringLiteral(a.value + b.value);
    if (t.isNumericLiteral(a) && t.isNumericLiteral(b)) return t.numericLiteral(a.value + b.value);
    return null;
  };

  for (let round = 0; round < 12; round++) {
    let prog = false;
    for (const pool of pools) {
      for (const a of pool.assigns) {
        if (pool.containers.has(a.idx)) continue;
        if (a.op === '=' || a.op === '+=') {
          const v = fold(pool, a.right);
          if (!v) continue;
          if (a.op === '=') {
            const cur = pool.values.get(a.idx);
            if (!cur || !eq(cur, v)) { pool.values.set(a.idx, v); prog = true; }
          } else {
            const cur = pool.values.get(a.idx);
            const merged = cur ? concat(cur, v) : t.cloneNode(v, true);
            if (merged && (!cur || !eq(cur, merged))) { pool.values.set(a.idx, merged); prog = true; }
          }
        }
      }
    }
    if (!prog) break;
  }

  for (const pool of pools) for (const c of pool.containers) pool.values.delete(c);
  return { pools, byBinding, byName, resolve };
}

function eq(a, b) {
  if (a.type !== b.type) return false;
  if (t.isStringLiteral(a)) return a.value === b.value;
  if (t.isNumericLiteral(a)) return a.value === b.value;
  if (t.isBooleanLiteral(a)) return a.value === b.value;
  return false;
}

// ---------------------------------------------------------------- passes
function doInline(ast, ctx) {
  let replaced = 0, skipContainer = 0, skipLhs = 0, holes = 0;
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !t.isNumericLiteral(property)) return;
      const pool = ctx.resolve(p, object.name);
      if (!pool) return;
      const idx = property.value;
      if (pool.containers.has(idx)) { skipContainer++; return; }
      const par = p.parent;
      if (t.isAssignmentExpression(par) && par.left === p.node) { skipLhs++; return; }
      if (t.isUpdateExpression(par)) { skipLhs++; return; }
      if (t.isUnaryExpression(par) && par.operator === 'delete') { skipLhs++; return; }
      const lit = pool.values.get(idx);
      if (!lit) { holes++; return; }
      p.replaceWith(t.cloneNode(lit, true));
      replaced++;
    },
  });
  return { replaced, skipContainer, skipLhs, holes };
}

function doFlatten(ast) {
  const stats = { flattened: 0, skip_cond: 0, skip_noinit: 0, skip_shape: 0, skip_cycle: 0 };
  const keyOf = (n) => {
    if (t.isIdentifier(n)) return n.name;
    if (t.isMemberExpression(n) && t.isIdentifier(n.object) && t.isNumericLiteral(n.property))
      return `${n.object.name}[${n.property.value}]`;
    return null;
  };
  const numOf = (n) => (t.isNumericLiteral(n) ? n.value : null);

  for (let round = 0; round < 20000; round++) {
    let found = null;
    traverse(ast, {
      ForStatement(p) {
        if (found) return;
        const { init, test, body } = p.node;
        if (!test || !t.isBinaryExpression(test)) return;
        if (!['!==', '!='].includes(test.operator)) return;
        const stmts = t.isBlockStatement(body) ? body.body : [body];
        if (stmts.length !== 1 || !t.isSwitchStatement(stmts[0])) return;
        const sw = stmts[0];
        const discKey = keyOf(sw.discriminant);
        if (!discKey || discKey !== keyOf(test.left)) return;
        const exitV = numOf(test.right);
        if (exitV === null) return;
        const cases = new Map();
        for (const c of sw.cases) {
          if (!c.test) return;
          const v = numOf(c.test);
          if (v === null) return;
          cases.set(v, c.consequent);
        }
        if (cases.size < 2) return;

        for (const [_, b] of cases) {
          for (const s of b) {
            if (!t.isExpressionStatement(s) || !t.isAssignmentExpression(s.expression)) continue;
            const a = s.expression;
            if (keyOf(a.left) !== discKey) continue;
            if (a.operator !== '=' || numOf(a.right) === null) { stats.skip_cond++; return; }
          }
        }

        let cur = null;
        if (init) {
          if (t.isVariableDeclaration(init) && init.declarations.length === 1)
            cur = numOf(init.declarations[0].init);
          else if (t.isAssignmentExpression(init)) cur = numOf(init.right);
        }
        if (cur === null) {
          const sp = p.getStatementParent();
          if (sp && sp.parent && t.isBlockStatement(sp.parent)) {
            const sibs = sp.parent.body;
            const ci = sibs.indexOf(sp.node);
            for (let i = ci - 1; i >= 0; i--) {
              const s = sibs[i];
              if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
                const a = s.expression;
                if (a.operator === '=' && keyOf(a.left) === discKey && numOf(a.right) !== null) {
                  cur = numOf(a.right); break;
                }
              } else if (t.isVariableDeclaration(s)) {
                let hit = false;
                for (const d of s.declarations) {
                  if (t.isIdentifier(d.id) && d.id.name === discKey && numOf(d.init) !== null) {
                    cur = numOf(d.init); hit = true;
                  }
                }
                if (hit) break;
              }
            }
          }
        }
        if (cur === null) { stats.skip_noinit++; return; }

        const order = [];
        const seen = new Set();
        let c2 = cur, steps = 0;
        while (c2 !== null && c2 !== exitV && !seen.has(c2) && cases.has(c2)) {
          seen.add(c2); order.push(c2);
          let next = null;
          for (const s of cases.get(c2)) {
            if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
              const a = s.expression;
              if (a.operator === '=' && keyOf(a.left) === discKey && numOf(a.right) !== null)
                next = numOf(a.right);
            }
          }
          c2 = next;
          if (++steps > 20000) { stats.skip_cycle++; return; }
        }
        if (!order.length) { stats.skip_shape++; return; }

        found = { path: p, discKey, cases, order };
      },
    });
    if (!found) break;

    const { path: fp, discKey, cases, order } = found;
    const out = [];
    for (const k of order) {
      for (const s of cases.get(k)) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && keyOf(a.left) === discKey && numOf(a.right) !== null) continue;
        }
        if (t.isBreakStatement(s)) continue;
        out.push(t.cloneNode(s, true));
      }
    }
    fp.replaceWith(t.blockStatement(out));
    stats.flattened++;
  }
  return stats;
}

function doCleanup(ast, ctx) {
  // 统计每个槽位残留读取
  const counts = new Map();
  for (const pool of ctx.pools) {
    const m = new Map();
    for (const i of pool.values.keys()) m.set(i, 0);
    for (const i of pool.containers) m.set(i, 0);
    counts.set(pool, m);
  }
  let unknown = 0;
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !t.isNumericLiteral(property)) return;
      const pool = ctx.resolve(p, object.name);
      if (!pool) return;
      const m = counts.get(pool);
      const par = p.parent;
      if (t.isAssignmentExpression(par) && par.left === p.node) return;
      if (t.isUpdateExpression(par)) return;
      if (!m.has(property.value)) { unknown++; return; }
      m.set(property.value, m.get(property.value) + 1);
    },
  });

  const safe = (n) => t.isStringLiteral(n) || t.isNumericLiteral(n) || t.isBooleanLiteral(n)
    || t.isNullLiteral(n) || t.isObjectExpression(n) || t.isArrayExpression(n)
    || t.isFunctionExpression(n) || t.isArrowFunctionExpression(n)
    || t.isRegExpLiteral(n) || (t.isIdentifier(n) && n.name === 'undefined');

  let removed = 0, kept = 0;
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e)) return;
      const L = e.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!t.isNumericLiteral(L.property)) return;
      const pool = ctx.resolve(p, L.object.name);
      if (!pool) return;
      const m = counts.get(pool);
      const idx = L.property.value;
      if (!m || !m.has(idx)) { kept++; return; }
      // 容器槽：残留必须为 0 才敢删
      if (m.get(idx) > 0) { kept++; return; }
      if (e.operator !== '=' || !safe(e.right)) { kept++; return; }
      p.remove(); removed++;
    },
  });

  // 删掉彻底没用的池声明
  let decls = 0;
  for (const pool of ctx.pools) {
    const m = counts.get(pool);
    if (!m) continue;
    if ([...m.values()].some(v => v > 0)) continue;
    const dp = pool.declPath;
    if (!dp || !dp.node) continue;
    try {
      if (t.isVariableDeclarator(dp.node) && dp.parentPath
          && t.isVariableDeclaration(dp.parentPath.node)
          && dp.parentPath.node.declarations.length === 1) {
        dp.parentPath.remove(); decls++;
      } else if (t.isAssignmentExpression(dp.node) && dp.parentPath
                 && dp.parentPath.isExpressionStatement()) {
        dp.parentPath.remove(); decls++;
      }
    } catch (e) {}
  }
  return { removed, kept, decls };
}

function doUnescape(ast) {
  let n = 0;
  traverse(ast, {
    StringLiteral(p) {
      if (p.node.extra && typeof p.node.extra.raw === 'string'
          && p.node.extra.raw.includes('\\')) { delete p.node.extra; n++; }
    },
  });
  return { unescaped: n };
}

function doAntidebug(ast) {
  let n = 0;
  traverse(ast, { DebuggerStatement(p) { p.remove(); n++; } });
  return { debuggerRemoved: n };
}

function doOutbound(ast) {
  const PAT = ['notification.jscrambler.com', '/webservice/event/', 'webservice/event',
               'googletagmanager.com', 'google-analytics.com'];
  const victims = [];
  const src = (n) => { try { return generate(n, { compact: true }).code || ''; } catch (e) { return ''; } };
  traverse(ast, {
    CallExpression(p) {
      const s = src(p.node);
      const h = PAT.find(x => s.includes(x));
      if (h) victims.push({ p, h, s: s.slice(0, 100) });
    },
    NewExpression(p) {
      const s = src(p.node);
      const h = PAT.find(x => s.includes(x));
      if (h) victims.push({ p, h, s: s.slice(0, 100) });
    },
  });
  const out = [];
  for (const v of victims) {
    try { v.p.replaceWith(t.void0 ? t.void0() : t.unaryExpression('void', t.numericLiteral(0)));
          out.push({ kind: v.h, snippet: v.s }); } catch (e) {}
  }
  return { count: out.length, sample: out.slice(0, 5) };
}

// ---------------------------------------------------------------- 主流程
function runStep(name, code, fn, compact) {
  let ast;
  try { ast = parse(code); }
  catch (e) { log(`  [${name}] 输入解析失败 ${e.message}`); return { ok: false, code, stats: {} }; }

  let ctx = null;
  if (fn.needsPools) {
    try { ctx = analyze(ast); }
    catch (e) { log(`  [${name}] 池分析异常 ${e.message}`); return { ok: false, code, stats: {} }; }
    log(`    池 ${ctx.pools.length}: ` + ctx.pools.map(p =>
      `${p.name}(lit ${p.values.size}/obj ${p.containers.size})`).join(' '));
  }

  let stats;
  try { stats = fn(ast, ctx) || {}; }
  catch (e) {
    log(`  [${name}] 异常 ${e.message}`);
    log('    ' + (e.stack || '').split('\n').slice(1, 4).join('\n    '));
    return { ok: false, code, stats: {} };
  }

  let out;
  try { out = gen(ast, compact); }
  catch (e) { log(`  [${name}] 生成失败 ${e.message}`); return { ok: false, code, stats }; }

  const err = validate(out);
  if (err) {
    log(`  [${name}] 输出语法失败 ${err.message} @${err.loc ? err.loc.line + ':' + err.loc.column : '?'}`);
    if (err.loc && err.loc.line) {
      const ls = out.split('\n');
      const L = err.loc.line - 1, C = err.loc.column || 0;
      if (ls[L]) log('    ' + JSON.stringify(ls[L].slice(Math.max(0, C - 90), C + 150)));
    }
    return { ok: false, code, stats };
  }

  log(`  [${name}] OK ${code.length} -> ${out.length} ${JSON.stringify(stats)}`);
  return { ok: true, code: out, stats };
}

const P_INLINE = (ast, ctx) => doInline(ast, ctx);
P_INLINE.needsPools = true;
const P_CLEAN = (ast, ctx) => doCleanup(ast, ctx);
P_CLEAN.needsPools = true;

function main() {
  const argv = process.argv.slice(2);
  const compact = argv.includes('--compact');
  const [inp, outp] = argv.filter(a => !a.startsWith('--'));
  if (!inp || !outp) { console.error('用法: node ast_deob5.js <in> <out> [--compact]'); process.exit(2); }

  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars  compact=${compact}`);

  let code = raw;
  const report = { input_chars: raw.length, steps: {} };
  const plan = [
    ['inline', P_INLINE],
    ['flatten', doFlatten],
    ['cleanup', P_CLEAN],
    ['unescape', doUnescape],
    ['antidebug', doAntidebug],
    ['outbound', doOutbound],
  ];
  for (const [name, fn] of plan) {
    const r = runStep(name, code, fn, compact);
    report.steps[name] = { ok: r.ok, stats: r.stats };
    if (r.ok) code = r.code;
    else log(`  [${name}] 回退（保留上一步结果）`);
  }

  const err = validate(code);
  if (err) { log('最终语法 FAIL: ' + err.message); process.exit(1); }
  log('最终语法 OK');

  report.output_chars = code.length;
  fs.writeFileSync(outp, code, 'utf8');
  log(`已写 ${outp}  ${code.length} chars`);
  log('report: ' + JSON.stringify(report));
}

main();
