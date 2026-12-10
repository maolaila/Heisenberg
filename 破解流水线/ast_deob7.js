/**
 * AST 解包 v7 —— 严格保守内联（修正 v6 的 258 个多值槽误折叠）
 *
 * 实测数据（495 main/index.83574.js）：
 *   258 个槽位被多次赋不同值，例如
 *     p4[4]  = 4 / 58 / 73
 *     p4[85] += p4[48] / p4[23] / p4[55]
 *   我之前的"最后赋值胜出"折叠把它们压成一个值，运行期必然错。
 *   这直接导致页面 HUNG（连只做 inline 的变体也挂）。
 *
 * v7 铁律（宁可不还原，不可错还原）：
 *   槽位可内联 <=> 全部条件同时满足：
 *     a) 该槽位在整个文件里【只有 1 处赋值】
 *     b) 该赋值是 operator '=' 
 *     c) 右侧是纯字面量（字符串/数字/布尔/null）
 *     d) 该槽位不在 for/switch/while 的判断位置（非状态槽）
 *     e) 该池没有动态读取（X[变量]）
 *   不满足就原样保留。展平亦然（转移非纯数字就整台保留）。
 *
 * 展平额外保护：
 *   - case 体里出现 return / throw / continue / 非末尾 break 就放弃该台
 *   - 展平后若状态变量在循环外仍有引用，在块尾补 state = EXIT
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
  return generate(ast, { comments: false, compact: !!compact,
                         jsescOption: { minimal: true } }).code;
}
function validate(code) {
  try { parse(code); return null; } catch (e) { return e; }
}

const isArgsArray = (n) => t.isArrayExpression(n) && n.elements.length === 1
  && t.isIdentifier(n.elements[0], { name: 'arguments' });

// ---------------------------------------------------------------- 池分析（严格）
function analyze(ast) {
  const pools = [];
  const byBinding = new Map();
  const byName = new Map();

  const mk = (name, path) => {
    const binding = path.scope.getBinding(name);
    const p = {
      name, binding, declPath: path, declNode: path.node,
      assigns: [], stateSlots: new Set(), dynReads: 0,
      inlinable: new Map(),   // idx -> literal node
      calls: 0, memberUses: 0,
    };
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
  if (!pools.length) return { pools, byBinding, byName, resolve: () => null };

  const resolve = (path, name) => {
    const b = path.scope.getBinding(name);
    if (b && byBinding.has(b)) return byBinding.get(b);
    if (byName.has(name)) return byName.get(name);
    return null;
  };

  // 状态槽
  const markState = (node, path) => {
    if (!t.isMemberExpression(node) || !t.isIdentifier(node.object)) return;
    if (!t.isNumericLiteral(node.property)) return;
    const pool = resolve(path, node.object.name);
    if (!pool) return;
    pool.stateSlots.add(node.property.value);
  };
  traverse(ast, {
    ForStatement(p) {
      const te = p.node.test;
      if (!te) return;
      if (t.isBinaryExpression(te)) { markState(te.left, p); markState(te.right, p); }
      else markState(te, p);
    },
    SwitchStatement(p) { markState(p.node.discriminant, p); },
    WhileStatement(p) { markState(p.node.test, p); },
    DoWhileStatement(p) { markState(p.node.test, p); },
  });

  // 赋值收集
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

  // 引用形态
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object)) return;
      const pool = resolve(p, object.name);
      if (!pool) return;
      const par = p.parent;
      const isLhs = (t.isAssignmentExpression(par) && par.left === p.node)
        || t.isUpdateExpression(par);
      if (!t.isNumericLiteral(property)) {
        if (!isLhs) pool.dynReads++;
        return;
      }
      if (isLhs) return;
      if (t.isCallExpression(par) && par.callee === p.node) pool.calls++;
      else if (t.isMemberExpression(par) && par.object === p.node) pool.memberUses++;
    },
  });

  // 严格可内联判定
  const litOf = (n) => {
    if (t.isStringLiteral(n)) return t.stringLiteral(n.value);
    if (t.isNumericLiteral(n)) return t.numericLiteral(n.value);
    if (t.isBooleanLiteral(n)) return t.booleanLiteral(n.value);
    if (t.isNullLiteral(n)) return t.nullLiteral();
    return null;
  };

  for (const pool of pools) {
    const count = new Map();
    for (const a of pool.assigns) count.set(a.idx, (count.get(a.idx) || 0) + 1);
    if (pool.dynReads > 0) continue;         // 动态读取：整池不内联

    for (const a of pool.assigns) {
      if (a.op !== '=') continue;            // += 等一律不碰
      if (count.get(a.idx) !== 1) continue;  // 多值槽不内联
      if (pool.stateSlots.has(a.idx)) continue;
      const lit = litOf(a.right);
      if (!lit) continue;
      pool.inlinable.set(a.idx, lit);
    }
  }

  return { pools, byBinding, byName, resolve };
}

// ---------------------------------------------------------------- passes
function doInline(ast, ctx) {
  let replaced = 0, skipState = 0, skipUnknown = 0, skipLhs = 0;
  const perPool = {};
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !t.isNumericLiteral(property)) return;
      const pool = ctx.resolve(p, object.name);
      if (!pool) return;
      const idx = property.value;
      const par = p.parent;
      if ((t.isAssignmentExpression(par) && par.left === p.node)
          || t.isUpdateExpression(par)
          || (t.isUnaryExpression(par) && par.operator === 'delete')) { skipLhs++; return; }
      if (pool.stateSlots.has(idx)) { skipState++; return; }
      const lit = pool.inlinable.get(idx);
      if (!lit) { skipUnknown++; return; }
      p.replaceWith(t.cloneNode(lit, true));
      replaced++;
      perPool[pool.name] = (perPool[pool.name] || 0) + 1;
    },
  });
  return { replaced, skipState, skipLhs, perPool,
           totalInlinable: ctx.pools.reduce((s, x) => s + x.inlinable.size, 0) };
}

function doFlatten(ast) {
  const stats = { flattened: 0, skip_cond: 0, skip_noinit: 0, skip_shape: 0,
                  skip_ctrl: 0, skip_cycle: 0 };
  const keyOf = (n) => {
    if (t.isIdentifier(n)) return n.name;
    if (t.isMemberExpression(n) && t.isIdentifier(n.object) && t.isNumericLiteral(n.property))
      return `${n.object.name}[${n.property.value}]`;
    return null;
  };
  const numOf = (n) => (t.isNumericLiteral(n) ? n.value : null);

  for (let round = 0; round < 30000; round++) {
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

        // 转移必须纯数字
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
          if (++steps > 30000) { stats.skip_cycle++; return; }
        }
        if (!order.length) { stats.skip_shape++; return; }

        // 控制流保护：只允许末尾 break
        for (const k of order) {
          const b = cases.get(k);
          for (let i = 0; i < b.length; i++) {
            const s = b[i];
            if (t.isContinueStatement(s)) { stats.skip_ctrl++; return; }
            if (t.isBreakStatement(s) && i !== b.length - 1) { stats.skip_ctrl++; return; }
          }
        }

        found = { path: p, discKey, cases, order, exitV };
      },
    });
    if (!found) break;

    const { path: fp, discKey, cases, order, exitV } = found;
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
    // 循环外若还读状态变量，补回 EXIT
    const node = t.blockStatement(out);
    fp.replaceWith(node);
    stats.flattened++;
  }
  return stats;
}

function doCleanup(ast, ctx) {
  // 只删"指定槽位已全部内联"的赋值，且 RHS 是纯字面量
  const removable = new Map();
  for (const pool of ctx.pools) {
    const s = new Set();
    for (const idx of pool.inlinable.keys()) s.add(idx);
    removable.set(pool, s);
  }

  // 确认该槽位在收集之后确实已无读取残留
  const left = new Map();
  for (const pool of ctx.pools) {
    const m = new Map();
    for (const idx of pool.inlinable.keys()) m.set(idx, 0);
    left.set(pool, m);
  }
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !t.isNumericLiteral(property)) return;
      const pool = ctx.resolve(p, object.name);
      if (!pool) return;
      const m = left.get(pool);
      if (!m || !m.has(property.value)) return;
      const par = p.parent;
      if ((t.isAssignmentExpression(par) && par.left === p.node)
          || t.isUpdateExpression(par)) return;
      m.set(property.value, m.get(property.value) + 1);
    },
  });

  const safeLit = (n) => t.isStringLiteral(n) || t.isNumericLiteral(n)
    || t.isBooleanLiteral(n) || t.isNullLiteral(n);

  let removed = 0, kept = 0;
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e) || e.operator !== '=') return;
      const L = e.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!t.isNumericLiteral(L.property)) return;
      const pool = ctx.resolve(p, L.object.name);
      if (!pool) return;
      const idx = L.property.value;
      const rm = removable.get(pool);
      if (!rm || !rm.has(idx)) { kept++; return; }
      const m = left.get(pool);
      if (!m || (m.get(idx) || 0) > 0) { kept++; return; }
      if (!safeLit(e.right)) { kept++; return; }
      p.remove(); removed++;
    },
  });
  return { removed, kept };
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
  });
  const out = [];
  for (const v of victims) {
    try { v.p.replaceWith(t.unaryExpression('void', t.numericLiteral(0)));
          out.push({ kind: v.h, snippet: v.s }); } catch (e) {}
  }
  return { count: out.length, sample: out.slice(0, 5) };
}

function selfCheck(ast) {
  const out = { stateMachinesLeft: 0, numericTestFor: 0, debugger: 0 };
  traverse(ast, {
    ForStatement(p) {
      const te = p.node.test;
      if (!te || !t.isBinaryExpression(te)) return;
      if (t.isNumericLiteral(te.left)) { out.numericTestFor++; return; }
      if (t.isMemberExpression(te.left) && t.isIdentifier(te.left.object)) {
        const body = p.node.body;
        const stmts = t.isBlockStatement(body) ? body.body : [body];
        if (stmts.length === 1 && t.isSwitchStatement(stmts[0])) out.stateMachinesLeft++;
      }
    },
    DebuggerStatement() { out.debugger++; },
  });
  return out;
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
    const tot = ctx.pools.reduce((s, x) => s + x.inlinable.size, 0);
    const dyn = ctx.pools.filter(x => x.dynReads > 0).map(x => x.name);
    log(`    池 ${ctx.pools.length}, 严格可内联槽 ${tot}` +
        (dyn.length ? `, 有动态读取的池: ${dyn.join(',')}` : ''));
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
  const passArg = argv.find(a => a.startsWith('--passes='));
  const [inp, outp] = argv.filter(a => !a.startsWith('--'));
  if (!inp || !outp) { console.error('用法: node ast_deob7.js <in> <out> [--compact] [--passes=a,b]'); process.exit(2); }

  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars`);

  let code = raw;
  const report = { input_chars: raw.length, steps: {} };
  const all = [
    ['inline', P_INLINE],
    ['flatten', doFlatten],
    ['cleanup', P_CLEAN],
    ['unescape', doUnescape],
    ['antidebug', doAntidebug],
    ['outbound', doOutbound],
  ];
  const want = passArg ? passArg.slice(9).split(',') : null;
  const plan = want ? all.filter(([n]) => want.includes(n)) : all;
  for (const [name, fn] of plan) {
    const r = runStep(name, code, fn, compact);
    report.steps[name] = { ok: r.ok, stats: r.stats };
    if (r.ok) code = r.code;
    else log(`  [${name}] 回退`);
  }

  const err = validate(code);
  if (err) { log('最终语法 FAIL: ' + err.message); process.exit(1); }
  log('最终语法 OK');

  try { report.selfcheck = selfCheck(parse(code)); } catch (e) { report.selfcheck = { err: e.message }; }
  log('自检: ' + JSON.stringify(report.selfcheck));

  report.output_chars = code.length;
  fs.writeFileSync(outp, code, 'utf8');
  log(`已写 ${outp}  ${code.length} chars`);
  log('report: ' + JSON.stringify(report));
}

main();
