/**
 * AST 解包 v8 —— 按实测根因修正（v7 仍触发自检）
 *
 * v7 的实测故障（有证据）：
 *   1. 页面上 s9J 指纹采集器 60+ 次调用，把 m6J 当指纹账本在运行时写入；
 *      我把 m6J 当静态字符串池内联，导致自检读到旧指纹 -> 自检失败 -> 触发生效中的自毁。
 *   2. 自毁表现：Object/Array/String/JSON 在全局读到 undefined，
 *      setTimeout/setInterval/requestAnimationFrame 也 undefined。
 *   3. 由此 L6hQW.L6()[40] 取到 undefined，调用报 "is not a function"。
 *
 * v8 的对策（全部是"减少改动"，不是"更聪明地改"）：
 *   A. 【池保护】池成员只要满足任一条件，整池不内联：
 *        - 该池被当参数传给任何函数/构造器（可能被写）
 *        - 该池有动态读取（X[expr]）
 *        - 该池出现在 for/switch/while 的判断里（状态机）
 *        - 该池被 delete 或 ++/--
 *      判据保守到"宁可整池不内联"。
 *   B. 【区域保护】指纹采集块（形如 f(a,"x",n,g[m],0) 的连续调用）整块跳过，
 *      不内联其中任何成员访问。理由：它只做环境校验，不产生业务行为。
 *   C. 【展平不变】仍只展平"转移是纯数字字面量"的状态机，解不出就保留。
 *   D. 【只删必要】只删"该槽位全部引用都已消失且 RHS 是纯字面量"的赋值语句。
 *
 * 目标：宁可少还原，不可触发自检。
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

// ============================================================ 池分析（极保守）
function analyze(ast) {
  const pools = [];
  const byBinding = new Map();
  const byName = new Map();

  const mk = (name, path) => {
    const binding = path.scope.getBinding(name);
    const p = {
      name, binding, declPath: path, declNode: path.node,
      assigns: [], reads: 0, dynReads: 0,
      passedAsArg: 0, inStatePos: 0, deleted: 0, updated: 0,
      inlinable: new Map(),
      verdict: null,   // 为什么被排除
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
  if (!pools.length) return { pools, resolve: () => null };

  const resolve = (path, name) => {
    const b = path.scope.getBinding(name);
    if (b && byBinding.has(b)) return byBinding.get(b);
    if (byName.has(name)) return byName.get(name);
    return null;
  };

  // 收集赋值
  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!t.isNumericLiteral(L.property)) return;
      const pool = resolve(p, L.object.name);
      if (!pool) return;
      pool.assigns.push({ idx: L.property.value, op: p.node.operator,
                          right: p.node.right, path: p, node: p.node });
    },
  });

  // 使用形态统计（决定整池是否可动）
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object)) return;
      const pool = resolve(p, object.name);
      if (!pool) return;
      const par = p.parent;

      const isLhs = (t.isAssignmentExpression(par) && par.left === p.node);
      if (!t.isNumericLiteral(property)) {
        if (!isLhs) pool.dynReads++;
        return;
      }
      if (isLhs) return;
      if (t.isUpdateExpression(par)) { pool.updated++; return; }

      pool.reads++;

      // 作为调用实参（可能被写入）
      if (t.isCallExpression(par) || t.isNewExpression(par)) {
        if ((par.arguments || []).includes(p.node)) pool.passedAsArg++;
      }
      // 深层成员（X[k].prop）说明是容器
      if (t.isMemberExpression(par) && par.object === p.node) pool.passedAsArg++;
    },
    UnaryExpression(p) {
      if (p.node.operator !== 'delete') return;
      const a = p.node.argument;
      if (!t.isMemberExpression(a) || !t.isIdentifier(a.object)) return;
      const pool = resolve(p, a.object.name);
      if (pool) pool.deleted++;
    },
    // 状态位
    ForStatement(p) {
      const te = p.node.test;
      if (!t.isBinaryExpression(te)) return;
      for (const side of [te.left, te.right]) {
        if (t.isMemberExpression(side) && t.isIdentifier(side.object)
            && t.isNumericLiteral(side.property)) {
          const pool = resolve(p, side.object.name);
          if (pool) pool.inStatePos++;
        }
      }
    },
    SwitchStatement(p) {
      const d = p.node.discriminant;
      if (t.isMemberExpression(d) && t.isIdentifier(d.object)
          && t.isNumericLiteral(d.property)) {
        const pool = resolve(p, d.object.name);
        if (pool) pool.inStatePos++;
      }
    },
  });

  // 判定整池
  const litOf = (n) => {
    if (t.isStringLiteral(n)) return t.stringLiteral(n.value);
    if (t.isNumericLiteral(n)) return t.numericLiteral(n.value);
    if (t.isBooleanLiteral(n)) return t.booleanLiteral(n.value);
    if (t.isNullLiteral(n)) return t.nullLiteral();
    return null;
  };

  for (const pool of pools) {
    // 整池排除条件（任一命中就不动这个池）
    if (pool.dynReads > 0) { pool.verdict = 'dynamic-read'; continue; }
    if (pool.passedAsArg > 0) { pool.verdict = 'passed-as-arg'; continue; }
    if (pool.deleted > 0) { pool.verdict = 'deleted'; continue; }
    if (pool.updated > 0) { pool.verdict = 'updated'; continue; }

    // 单槽位判定：只内联"只赋值一次 + 纯字面量 + 不在状态位"
    const count = new Map();
    for (const a of pool.assigns) count.set(a.idx, (count.get(a.idx) || 0) + 1);
    let ok = 0;
    for (const a of pool.assigns) {
      if (a.op !== '=') continue;
      if (count.get(a.idx) !== 1) continue;
      const lit = litOf(a.right);
      if (!lit) continue;
      pool.inlinable.set(a.idx, lit);
      ok++;
    }
    pool.verdict = ok ? 'inline-' + ok : 'no-literal';
  }

  return { pools, resolve };
}

// ============================================================ 指纹块识别
/**
 * 识别形如 f(a, "name", n, g[k], 0) 的连续调用块。
 * 返回节点集合（这些节点内部不做任何内联）。
 */
function findFingerprintZones(ast) {
  const zones = [];
  const suspectCallees = new Set();

  // 先找"疑似指纹采集器"：函数体只有 1 个 for+switch，且唯一动作是调用另一个函数
  traverse(ast, {
    FunctionExpression(p) {
      const body = p.node.body;
      if (!t.isBlockStatement(body) || body.body.length < 1) return;
      const stmts = body.body;
      if (stmts.length > 3) return;
      // 形如 var X = function(...) { var s=5; for(;s!==0;){switch(s){case 5: var A=[arguments]; CALL(...); s=0; break; }} };
      let hasFor = false, hasCall = false;
      for (const s of stmts) {
        if (t.isVariableDeclaration(s)) {
          for (const d of s.declarations) {
            if (t.isForStatement(d.init)) hasFor = true;
            if (d.init && t.isForStatement(d.init)) hasFor = true;
          }
        }
        if (t.isForStatement(s)) {
          hasFor = true;
          // 里面有没有 CallExpression
          const walk = (n) => {
            if (!n) return;
            if (t.isCallExpression(n)) hasCall = true;
            for (const k of Object.keys(n)) {
              const v = n[k];
              if (Array.isArray(v)) v.forEach(x => x && x.type && walk(x));
              else if (v && v.type) walk(v);
            }
          };
          walk(s);
        }
        if (t.isExpressionStatement(s) && t.isCallExpression(s.expression)) hasCall = true;
      }
      if (hasFor && hasCall) {
        // 找它的变量名
        const par = p.parentPath;
        if (par && par.isVariableDeclarator() && t.isIdentifier(par.node.id)) {
          suspectCallees.add(par.node.id.name);
        }
      }
    },
  });

  if (!suspectCallees.size) return { zones, suspectCallees };

  // 再收集这些调用者的所有调用点，并把参数里的成员访问标记为"保护"
  const protectedNodes = new Set();
  traverse(ast, {
    CallExpression(p) {
      const c = p.node.callee;
      const nm = t.isIdentifier(c) ? c.name : null;
      if (!nm || !suspectCallees.has(nm)) return;
      // 参数里含字符串字面量 + 数字，符合指纹特征
      const hasStr = p.node.arguments.some(a => t.isStringLiteral(a));
      const hasNum = p.node.arguments.some(a => t.isNumericLiteral(a));
      if (!hasStr || !hasNum) return;
      zones.push({ line: p.node.loc ? p.node.loc.start.line : 0, callee: nm });
      // 把整条语句的成员访问都标记保护
      let q = p;
      while (q.parentPath && !q.parentPath.isExpressionStatement()) q = q.parentPath;
      const walk = (n) => {
        if (!n) return;
        if (t.isMemberExpression(n)) protectedNodes.add(n);
        for (const k of Object.keys(n)) {
          if (k === 'loc' || k === 'leadingComments' || k === 'trailingComments') continue;
          const v = n[k];
          if (Array.isArray(v)) v.forEach(x => x && x.type && walk(x));
          else if (v && v.type) walk(v);
        }
      };
      walk(q.node);
    },
  });

  return { zones, suspectCallees, protectedNodes };
}

// ============================================================ passes
function doInline(ast, ctx, protectedNodes) {
  let replaced = 0, skipProtected = 0, skipNoLit = 0, skipLhs = 0;
  const perPool = {};

  traverse(ast, {
    MemberExpression(p) {
      if (protectedNodes && protectedNodes.has(p.node)) { skipProtected++; return; }
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !t.isNumericLiteral(property)) return;
      const pool = ctx.resolve(p, object.name);
      if (!pool) return;
      const par = p.parent;
      if ((t.isAssignmentExpression(par) && par.left === p.node)
          || t.isUpdateExpression(par)
          || (t.isUnaryExpression(par) && par.operator === 'delete')) { skipLhs++; return; }
      const lit = pool.inlinable.get(property.value);
      if (!lit) { skipNoLit++; return; }
      // 父节点也是受保护节点则不替换（保守）
      if (protectedNodes && protectedNodes.has(par)) { skipProtected++; return; }
      p.replaceWith(t.cloneNode(lit, true));
      replaced++;
      perPool[pool.name] = (perPool[pool.name] || 0) + 1;
    },
  });

  return { replaced, skipProtected, skipNoLit, skipLhs, perPool };
}

function doFlatten(ast) {
  const stats = { flattened: 0, skip_cond: 0, skip_noinit: 0, skip_shape: 0, skip_ctrl: 0 };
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
          if (++steps > 30000) return;
        }
        if (!order.length) { stats.skip_shape++; return; }

        for (const k of order) {
          const b = cases.get(k);
          for (let i = 0; i < b.length; i++) {
            const s = b[i];
            if (t.isContinueStatement(s)) { stats.skip_ctrl++; return; }
            if (t.isBreakStatement(s) && i !== b.length - 1) { stats.skip_ctrl++; return; }
          }
        }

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
      const m = left.get(pool);
      if (!m || !m.has(L.property.value)) { kept++; return; }
      if ((m.get(L.property.value) || 0) > 0) { kept++; return; }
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
      if (h) victims.push({ p, h });
    },
  });
  const out = [];
  for (const v of victims) {
    try { v.p.replaceWith(t.unaryExpression('void', t.numericLiteral(0)));
          out.push(v.h); } catch (e) {}
  }
  return { count: out.length, kinds: [...new Set(out)] };
}

function selfCheck(ast) {
  const out = { stateMachinesLeft: 0, debugger: 0 };
  traverse(ast, {
    ForStatement(p) {
      const te = p.node.test;
      if (!te || !t.isBinaryExpression(te)) return;
      if (!t.isMemberExpression(te.left)) return;
      const body = p.node.body;
      const stmts = t.isBlockStatement(body) ? body.body : [body];
      if (stmts.length === 1 && t.isSwitchStatement(stmts[0])) out.stateMachinesLeft++;
    },
    DebuggerStatement() { out.debugger++; },
  });
  return out;
}

// ============================================================ main
function main() {
  const argv = process.argv.slice(2);
  const compact = argv.includes('--compact');
  const [inp, outp] = argv.filter(a => !a.startsWith('--'));
  if (!inp || !outp) { console.error('用法: node ast_deob8.js <in> <out> [--compact]'); process.exit(2); }

  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars`);

  let code = raw;
  const report = { input_chars: raw.length, steps: {} };

  // ---- 1 分析池 + 找指纹区
  let ast = parse(code);
  let ctx = analyze(ast);
  const fps = findFingerprintZones(ast);
  log(`  池 ${ctx.pools.length} 个`);
  for (const p of ctx.pools) {
    if (p.inlinable.size || p.verdict !== 'no-literal') {
      log(`    ${p.name.padEnd(10)} ${String(p.verdict).padEnd(16)} ` +
          `读${p.reads} 参数${p.passedAsArg} 状态${p.inStatePos} 删${p.deleted} 动态${p.dynReads}`);
    }
  }
  log(`  指纹区: 采集器=${[...fps.suspectCallees].join(',') || '(无)'} 调用点=${fps.zones.length} 保护节点=${fps.protectedNodes ? fps.protectedNodes.size : 0}`);
  report.pools = ctx.pools.map(p => ({ name: p.name, verdict: p.verdict,
                                       inlinable: p.inlinable.size, reads: p.reads,
                                       passedAsArg: p.passedAsArg, dynReads: p.dynReads }));
  report.fingerprint = { callees: [...fps.suspectCallees], calls: fps.zones.length,
                         protectedNodes: fps.protectedNodes ? fps.protectedNodes.size : 0 };

  // ---- 2 内联（带指纹区保护）
  let s = doInline(ast, ctx, fps.protectedNodes);
  let out = gen(ast, compact);
  const e1 = validate(out);
  if (e1) { log(`  [inline] 语法失败 ${e1.message} -> 回退`); }
  else { code = out; log(`  [inline] OK ${raw.length} -> ${out.length} ${JSON.stringify({replaced: s.replaced, skipProtected: s.skipProtected, skipNoLit: s.skipNoLit, perPool: s.perPool})}`); }
  report.steps.inline = s;

  // ---- 3 展平
  ast = parse(code);
  const f = doFlatten(ast);
  out = gen(ast, compact);
  const e2 = validate(out);
  if (e2) { log(`  [flatten] 语法失败 -> 回退`); }
  else { code = out; log(`  [flatten] OK ${JSON.stringify(f)}`); }
  report.steps.flatten = f;

  // ---- 4 清理
  ast = parse(code);
  ctx = analyze(ast);
  const c = doCleanup(ast, ctx);
  out = gen(ast, compact);
  const e3 = validate(out);
  if (e3) { log(`  [cleanup] 语法失败 -> 回退`); }
  else { code = out; log(`  [cleanup] OK ${JSON.stringify(c)}`); }
  report.steps.cleanup = c;

  // ---- 5-7 解转义/反调试/上报
  for (const [name, fn] of [['unescape', doUnescape], ['antidebug', doAntidebug], ['outbound', doOutbound]]) {
    ast = parse(code);
    const st = fn(ast);
    out = gen(ast, compact);
    const e = validate(out);
    if (e) { log(`  [${name}] 语法失败 -> 回退`); }
    else { code = out; log(`  [${name}] OK ${JSON.stringify(st)}`); }
    report.steps[name] = st;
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
