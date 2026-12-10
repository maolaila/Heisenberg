/**
 * AST 解包 v4 —— 按实测 bug 修正
 *
 * 与 v3 的关键差异（每一条都对应一个已观测到的真实故障）：
 *   1. 【顺序】先展平（结构完整），再内联。v3 反了，导致状态变量被内联成字面量，
 *      for(;4!==3;) 永远跑不动。
 *   2. 【容器判定】X[n] = {} / function / 表达式 视为"容器槽"，永不内联、永不删除。
 *      v3 把 c3[7]={} 删掉了，导致 c3[7].pgw 报 "Cannot set properties of undefined"。
 *   3. 【作用域】按 babel binding 归属池，不按名字。同名 var 在不同函数里不会串味。
 *   4. 【展平严格模式】转移不是纯数字字面量（条件/计算）就整台保留分发器。
 *      标准允许非启动路径留残留；错展平比不展平更糟。
 *   5. 【清理判据】只删"残留读取数为 0"的槽位赋值，绝不按名字瞎删。
 *
 * 仍保留：解转义、反调试、上报切断、死代码清理。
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
    allowUndeclaredExports: true,
    errorRecovery: false,
    plugins: ['optionalChaining', 'nullishCoalescingOperator', 'objectRestSpread'],
  });
}

function gen(ast) {
  return generate(ast, { comments: false, compact: false,
                         jsescOption: { minimal: true } }).code;
}

function tryStep(name, code, fn) {
  let ast;
  try { ast = parse(code); }
  catch (e) { log(`  [${name}] 输入解析失败: ${e.message}`); return { ok: false, code }; }
  let stats;
  try { stats = fn(ast) || {}; }
  catch (e) {
    log(`  [${name}] 异常: ${e.message}`);
    log('    ' + (e.stack || '').split('\n').slice(1, 4).join('\n    '));
    return { ok: false, code };
  }
  let out;
  try { out = gen(ast); }
  catch (e) { log(`  [${name}] 生成失败: ${e.message}`); return { ok: false, code }; }
  try { parse(out); }
  catch (e) {
    log(`  [${name}] 输出语法失败: ${e.message} @${e.loc ? e.loc.line + ':' + e.loc.column : '?'}`);
    if (e.loc && e.loc.line) {
      const ls = out.split('\n');
      const L = e.loc.line - 1, C = e.loc.column || 0;
      if (ls[L]) log('    ' + JSON.stringify(ls[L].slice(Math.max(0, C - 90), C + 140)));
    }
    return { ok: false, code };
  }
  log(`  [${name}] OK ${code.length} -> ${out.length} ${JSON.stringify(stats)}`);
  return { ok: true, code, out, stats };
}

// ============================================================ 池识别（按 binding）
/**
 * 返回 { pools: [{ binding, name, values:Map<idx,node>, containers:Set<idx>,
 *                  assignments:[] }], implicit: Map<name, pool> }
 */
function analyzePools(ast) {
  const pools = [];
  const byBinding = new Map();
  const byGlobalName = new Map();

  const isArgsArray = (n) => t.isArrayExpression(n) && n.elements.length === 1
    && t.isIdentifier(n.elements[0], { name: 'arguments' });

  const addPool = (path, name) => {
    const binding = path.scope.getBinding(name);
    const pool = { binding: binding || null, name,
                   values: new Map(), containers: new Set(),
                   assigns: [], declPath: null };
    pools.push(pool);
    if (binding) byBinding.set(binding, pool);
    else byGlobalName.set(name, pool);
    return pool;
  };

  traverse(ast, {
    VariableDeclarator(p) {
      if (!t.isIdentifier(p.node.id) || !isArgsArray(p.node.init)) return;
      const pool = addPool(p, p.node.id.name);
      pool.declPath = p;
      pool.declParent = p.parentPath;
    },
    AssignmentExpression(p) {
      if (!isArgsArray(p.node.right) || !t.isIdentifier(p.node.left)) return;
      const pool = addPool(p, p.node.left.name);
      pool.declPath = p;
      pool.declParent = p.parentPath;
    },
  });

  if (!pools.length) return { pools, byBinding, byGlobalName };

  // 收集赋值（不进入嵌套函数体，保证作用域正确）
  const resolvePool = (p, name) => {
    const b = p.scope.getBinding(name);
    if (b && byBinding.has(b)) return byBinding.get(b);
    if (byGlobalName.has(name)) return byGlobalName.get(name);
    return null;
  };

  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!t.isNumericLiteral(L.property)) return;
      const pool = resolvePool(p, L.object.name);
      if (!pool) return;
      pool.assigns.push({
        idx: L.property.value,
        op: p.node.operator,
        right: p.node.right,
        path: p,
      });
    },
  });

  const literalOf = (n) => {
    if (t.isStringLiteral(n)) return t.stringLiteral(n.value);
    if (t.isNumericLiteral(n)) return t.numericLiteral(n.value);
    if (t.isBooleanLiteral(n)) return t.booleanLiteral(n.value);
    if (t.isNullLiteral(n)) return t.nullLiteral();
    return null;
  };
  const isOpaque = (n) => t.isObjectExpression(n) || t.isArrayExpression(n)
    || t.isFunctionExpression(n) || t.isArrowFunctionExpression(n)
    || t.isNewExpression(n) || t.isCallExpression(n) || t.isClassExpression(n)
    || t.isIdentifier(n) || t.isMemberExpression(n) || t.isTemplateLiteral(n)
    || t.isUnaryExpression(n) || t.isBinaryExpression(n)
    || t.isConditionalExpression(n) || t.isLogicalExpression(n)
    || t.isThisExpression(n) || t.isSequenceExpression(n) || t.isRegExpLiteral(n);

  // 第一遍：字面量 / 容器标记
  for (const pool of pools) {
    for (const a of pool.assigns) {
      if (a.op === '=') {
        const lit = literalOf(a.right);
        if (lit) pool.values.set(a.idx, lit);
        else if (isOpaque(a.right)) pool.containers.add(a.idx);
      } else if (a.op === '+=') {
        // 先占位，下面多轮求值
      } else {
        pool.containers.add(a.idx);
      }
    }
  }

  // 多轮求值（+ 与 += 链）
  for (let round = 0; round < 12; round++) {
    let prog = false;
    for (const pool of pools) {
      for (const a of pool.assigns) {
        if (pool.containers.has(a.idx)) continue;
        if (a.op === '=' && t.isBinaryExpression(a.right) && a.right.operator === '+') {
          const v = evalConcat(pool, a.right);
          if (v) {
            if (!pool.values.has(a.idx) || !sameLit(pool.values.get(a.idx), v)) {
              pool.values.set(a.idx, v); prog = true;
            }
          }
        } else if (a.op === '+=') {
          const add = evalConcat(pool, a.right);
          if (!add) continue;
          const prev = pool.values.get(a.idx);
          if (!prev) { pool.values.set(a.idx, t.cloneNode(add, true)); prog = true; }
          else {
            const merged = mergeConcat(prev, add);
            if (merged) {
              if (!sameLit(prev, merged)) { pool.values.set(a.idx, merged); prog = true; }
            }
          }
        }
      }
    }
    if (!prog) break;
  }

  // 冲突：同槽既字面量又容器 -> 按容器处理（保守）
  for (const pool of pools) {
    for (const c of pool.containers) pool.values.delete(c);
  }

  return { pools, byBinding, byGlobalName };
}

function sameLit(a, b) {
  if (a.type !== b.type) return false;
  if (t.isStringLiteral(a)) return a.value === b.value;
  if (t.isNumericLiteral(a)) return a.value === b.value;
  if (t.isBooleanLiteral(a)) return a.value === b.value;
  return false;
}

function mergeConcat(prev, add) {
  if (t.isStringLiteral(prev) && t.isStringLiteral(add))
    return t.stringLiteral(prev.value + add.value);
  if (t.isNumericLiteral(prev) && t.isNumericLiteral(add))
    return t.numericLiteral(prev.value + add.value);
  return null;
}

/** 求 X[i] + "lit" 或 "lit" + X[i] 的常量值 */
function evalConcat(pool, expr) {
  if (t.isStringLiteral(expr)) return t.stringLiteral(expr.value);
  if (t.isNumericLiteral(expr)) return t.numericLiteral(expr.value);
  if (t.isBinaryExpression(expr) && expr.operator === '+') {
    const l = evalConcat(pool, expr.left);
    const r = evalConcat(pool, expr.right);
    if (!l || !r) return null;
    return mergeConcat(l, r);
  }
  return null;
}

/** 展平状态机（严格：只认纯数字转移） */
function flattenStates(ast, poolsInfo) {
  const stats = { flattened: 0, skipped_conditional: 0, skipped_noinit: 0,
                  skipped_cycle: 0, skipped_shape: 0 };

  const keyOf = (n) => {
    if (t.isIdentifier(n)) return n.name;
    if (t.isMemberExpression(n) && t.isIdentifier(n.object)
        && t.isNumericLiteral(n.property))
      return `${n.object.name}[${n.property.value}]`;
    return null;
  };
  const numOf = (n) => (t.isNumericLiteral(n) ? n.value : null);

  for (let round = 0; round < 5000; round++) {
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
          if (!c.test) return;              // 有 default 就跳过
          const v = numOf(c.test);
          if (v === null) return;           // case 标签非数字就跳过
          cases.set(v, c.consequent);
        }
        if (cases.size < 2) return;

        // 转移必须全部是纯数字赋值，否则整台保留
        for (const [_, body2] of cases) {
          for (const s of body2) {
            if (!t.isExpressionStatement(s) || !t.isAssignmentExpression(s.expression)) continue;
            const a = s.expression;
            if (keyOf(a.left) !== discKey) continue;
            if (a.operator !== '=' || numOf(a.right) === null) {
              stats.skipped_conditional++;
              return;
            }
          }
        }

        // 初值
        let cur = null;
        if (init) {
          if (t.isVariableDeclaration(init) && init.declarations.length === 1)
            cur = numOf(init.declarations[0].init);
          else if (t.isAssignmentExpression(init))
            cur = numOf(init.right);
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
                if (a.operator === '=' && keyOf(a.left) === discKey
                    && numOf(a.right) !== null) {
                  cur = numOf(a.right);
                  break;
                }
              } else if (t.isVariableDeclaration(s)) {
                let hit = false;
                for (const d of s.declarations) {
                  if (t.isIdentifier(d.id) && d.id.name === discKey
                      && numOf(d.init) !== null) { cur = numOf(d.init); hit = true; }
                }
                if (hit) break;
              }
            }
          }
        }
        if (cur === null) { stats.skipped_noinit++; return; }

        // 走转移
        const order = [];
        const seen = new Set();
        let c2 = cur, steps = 0;
        while (c2 !== null && c2 !== exitV && !seen.has(c2) && cases.has(c2)) {
          seen.add(c2);
          order.push(c2);
          let next = null;
          for (const s of cases.get(c2)) {
            if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
              const a = s.expression;
              if (a.operator === '=' && keyOf(a.left) === discKey && numOf(a.right) !== null)
                next = numOf(a.right);
            }
          }
          c2 = next;
          if (++steps > 5000) { stats.skipped_cycle++; return; }
        }
        if (!order.length) { stats.skipped_shape++; return; }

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
          if (a.operator === '=' && keyOf(a.left) === discKey && numOf(a.right) !== null)
            continue;   // 状态转移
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

/** 内联读取（容器槽跳过；赋值目标跳过） */
function inlineReads(ast, poolsInfo) {
  const { byBinding, byGlobalName } = poolsInfo;
  let rep = 0, skippedContainer = 0, holes = 0;

  const resolvePool = (p, name) => {
    const b = p.scope.getBinding(name);
    if (b && byBinding.has(b)) return byBinding.get(b);
    if (byGlobalName.has(name)) return byGlobalName.get(name);
    return null;
  };

  traverse(ast, {
    MemberExpression(p) {
      if (!t.isIdentifier(p.node.object)) return;
      if (!t.isNumericLiteral(p.node.property)) return;
      const pool = resolvePool(p, p.node.object.name);
      if (!pool) return;
      const idx = p.node.property.value;
      if (pool.containers.has(idx)) { skippedContainer++; return; }

      const par = p.parent;
      if ((t.isAssignmentExpression(par) && par.left === p.node)) return;
      if (t.isUpdateExpression(par)) return;
      if (t.isUnaryExpression(par) && par.operator === 'delete') return;

      const lit = pool.values.get(idx);
      if (!lit) { holes++; return; }
      p.replaceWith(t.cloneNode(lit, true));
      rep++;
    },
  });
  return { replaced: rep, skippedContainer, holes };
}

/** 统计每个池槽位的残留读取数 */
function residualReads(ast, poolsInfo) {
  const { pools, byBinding, byGlobalName } = poolsInfo;
  const counts = new Map();
  for (const pool of pools) {
    counts.set(pool, new Map());
    for (const idx of new Set([...pool.values.keys(), ...pool.containers])) {
      counts.get(pool).set(idx, 0);
    }
  }
  const resolvePool = (p, name) => {
    const b = p.scope.getBinding(name);
    if (b && byBinding.has(b)) return byBinding.get(b);
    if (byGlobalName.has(name)) return byGlobalName.get(name);
    return null;
  };
  let other = 0;
  traverse(ast, {
    MemberExpression(p) {
      if (!t.isIdentifier(p.node.object) || !t.isNumericLiteral(p.node.property)) return;
      const pool = resolvePool(p, p.node.object.name);
      if (!pool) return;
      const m = counts.get(pool);
      const idx = p.node.property.value;
      if (!m.has(idx)) { other++; return; }
      const par = p.parent;
      if (t.isAssignmentExpression(par) && par.left === p.node) return;
      if (t.isUpdateExpression(par)) return;
      m.set(idx, (m.get(idx) || 0) + 1);
    },
  });
  return { counts, other };
}

/** 清理：只删"残留读取为 0 且 RHS 无副作用"的赋值 */
function cleanup(ast, poolsInfo) {
  const { pools } = poolsInfo;
  const { counts } = residualReads(ast, poolsInfo);

  const safeRhs = (n) => t.isStringLiteral(n) || t.isNumericLiteral(n)
    || t.isBooleanLiteral(n) || t.isNullLiteral(n)
    || t.isObjectExpression(n) || t.isArrayExpression(n)
    || t.isFunctionExpression(n) || t.isArrowFunctionExpression(n)
    || t.isRegExpLiteral(n) || (t.isIdentifier(n) && n.name === 'undefined');

  // 槽位 -> 是否可删
  const deletable = new Map();   // pool -> Set<idx>
  for (const pool of pools) {
    const s = new Set();
    const m = counts.get(pool) || new Map();
    for (const idx of m.keys()) {
      if ((m.get(idx) || 0) === 0) s.add(idx);
    }
    deletable.set(pool, s);
  }

  const resolvePool = (p, name) => {
    const b = p.scope.getBinding(name);
    return b && poolsInfo.byBinding.has(b) ? poolsInfo.byBinding.get(b) : null;
  };

  let removed = 0, kept = 0;
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e)) return;
      const L = e.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!t.isNumericLiteral(L.property)) return;
      const pool = resolvePool(p, L.object.name);
      if (!pool) return;
      const idx = L.property.value;
      const dl = deletable.get(pool);
      if (!dl || !dl.has(idx)) { kept++; return; }
      if (e.operator !== '=' || !safeRhs(e.right)) { kept++; return; }
      p.remove();
      removed++;
    },
  });

  // 删掉完全没人用的池声明（var X=[arguments]）
  let declsRemoved = 0;
  for (const pool of pools) {
    const m = counts.get(pool) || new Map();
    const anyLeft = [...m.values()].some(v => v > 0);
    if (anyLeft) continue;
    if (!pool.declParent) continue;
    try {
      const nod = pool.declPath.node;
      if (t.isVariableDeclarator(nod) && pool.declParent.parentPath
          && t.isVariableDeclaration(pool.declParent.node)
          && pool.declParent.node.declarations.length === 1) {
        pool.declParent.parentPath.remove();
        declsRemoved++;
      } else if (t.isAssignmentExpression(nod) && pool.declParent.isExpressionStatement()) {
        pool.declParent.remove();
        declsRemoved++;
      }
    } catch (e) { /* 已失效忽略 */ }
  }

  return { removed, kept, declsRemoved };
}

/** 解转义：清掉 extra.raw 让 generator 输出解码后的明文 */
function passUnescape(ast) {
  let n = 0;
  traverse(ast, {
    StringLiteral(p) {
      if (p.node.extra && p.node.extra.raw && p.node.extra.raw.includes('\\')) {
        delete p.node.extra;
        n++;
      }
    },
  });
  return { unescaped: n };
}

function passAntidebug(ast) {
  let dbg = 0;
  traverse(ast, { DebuggerStatement(p) { p.remove(); dbg++; } });
  return { debuggerRemoved: dbg };
}

function passOutbound(ast) {
  const PAT = ['notification.jscrambler.com', 'jscrambler.com',
               '/webservice/event/', 'webservice/event',
               'googletagmanager.com', 'google-analytics.com'];
  const victims = [];
  const srcOf = (n) => {
    try { const r = generate(n, { compact: true }); return r.code || ''; } catch (e) { return ''; }
  };
  traverse(ast, {
    CallExpression(p) {
      const s = srcOf(p.node);
      const h = PAT.find(x => s.includes(x));
      if (h) victims.push({ p, h, s: s.slice(0, 90) });
    },
    NewExpression(p) {
      const s = srcOf(p.node);
      const h = PAT.find(x => s.includes(x));
      if (h) victims.push({ p, h, s: s.slice(0, 90) });
    },
  });
  const removed = [];
  for (const v of victims) {
    try {
      v.p.replaceWith(t.unaryExpression('void', t.numericLiteral(0)));
      removed.push({ kind: v.h, snippet: v.s });
    } catch (e) {}
  }
  return { count: removed.length, removed: removed.slice(0, 6) };
}

/** 自检：找出可疑残留 */
function selfCheck(ast) {
  let forNum = 0, poolCalls = 0;
  traverse(ast, {
    ForStatement(p) {
      const te = p.node.test;
      if (te && t.isBinaryExpression(te) && t.isNumericLiteral(te.left)) forNum++;
    },
  });
  return { forWithNumericLiteralTest: forNum };
}

function main() {
  const [inp, outp] = process.argv.slice(2);
  if (!inp || !outp) { console.error('用法: node ast_deob4.js <in> <out>'); process.exit(2); }
  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars`);

  let code = raw;
  let ast = parse(code);

  const report = { file: inp.split(/[\\/]/).pop(), input_chars: raw.length };

  // ---- 0 解析池（只做分析，不改树）
  let poolsInfo;
  try { poolsInfo = analyzePools(ast); }
  catch (e) { log('池分析异常 ' + e.message); poolsInfo = { pools: [], byBinding: new Map(), byGlobalName: new Map() }; }
  report.pools = poolsInfo.pools.map(p => ({
    name: p.name,
    literal_slots: p.values.size,
    container_slots: p.containers.size,
    assigns: p.assigns.length,
  }));
  log(`  池 ${poolsInfo.pools.length} 个: ` + poolsInfo.pools.map(p =>
    `${p.name}(lit=${p.values.size},obj=${p.containers.size})`).join(' '));

  // ---- 1 展平（结构完整时）
  let r = tryStep('flatten', code, (a) => flattenStates(a, poolsInfo));
  report.flatten = r.stats || {};
  if (r.ok) { code = r.out; ast = parse(code); }

  // 展平后再分析一次（结构变了）
  poolsInfo = analyzePools(ast);

  // ---- 2 内联
  r = tryStep('inline', code, (a) => inlineReads(a, poolsInfo));
  report.inline = r.stats || {};
  if (r.ok) { code = r.out; ast = parse(code); }

  // ---- 3 清理
  poolsInfo = analyzePools(ast);
  r = tryStep('cleanup', code, (a) => cleanup(a, poolsInfo));
  report.cleanup = r.stats || {};
  if (r.ok) { code = r.out; ast = parse(code); }

  // ---- 4 解转义
  r = tryStep('unescape', code, passUnescape);
  report.unescape = r.stats || {};
  if (r.ok) code = r.out;

  // ---- 5 反调试
  r = tryStep('antidebug', code, passAntidebug);
  report.antidebug = r.stats || {};
  if (r.ok) code = r.out;

  // ---- 6 上报
  r = tryStep('outbound', code, passOutbound);
  report.outbound = r.stats || {};
  if (r.ok) code = r.out;

  // ---- 7 自检
  try { report.selfcheck = selfCheck(parse(code)); } catch (e) { report.selfcheck = { err: e.message }; }

  try { parse(code); log('最终语法 OK'); }
  catch (e) { log('最终语法 FAIL: ' + e.message); process.exit(1); }

  report.output_chars = code.length;
  fs.writeFileSync(outp, code, 'utf8');
  log(`已写 ${outp}  ${code.length} chars`);
  log('report: ' + JSON.stringify(report));
}

main();
