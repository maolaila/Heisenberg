/**
 * 正确的顺序：先内联"非状态"池成员（case 标签、比较值），再展平。
 *
 * 实测 495 的真实形态：
 *   for(;X[5]!==Y[10];) { switch(X[5]) { case Y[3]: ... } }
 *   -> 状态值、退出值、case 标签【全是池成员】
 *
 * 所以必须：
 *   step A: 内联所有池读取（含 for/switch 里的），但【保留 X[n] 作为赋值目标的】
 *   step B: 此时 for(;4!==3;) switch(4) { case 2: ... } -> 数字，可以展平
 *   step C: 展平
 *
 * 注意：step A 之后 X[n] 的赋值语句也要留着（因为状态机还要用它转移）！
 *   只有【展平完成后】才能删那些赋值。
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
  return generate(ast, { comments: false, compact: false,
                         jsescOption: { minimal: true } }).code;
}

function tryStep(name, code, fn) {
  let ast;
  try { ast = parse(code); }
  catch (e) {
    log(`  [${name}] 输入解析失败: ${e.message}`);
    return { ok: false, code };
  }
  let stats;
  try { stats = fn(ast) || {}; }
  catch (e) {
    log(`  [${name}] 异常: ${e.message}\n${e.stack.split('\n').slice(1,4).join('\n')}`);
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
      if (ls[e.loc.line - 1]) log('    ' + JSON.stringify(
        ls[e.loc.line - 1].slice(Math.max(0, (e.loc.column||0) - 100), (e.loc.column||0) + 150)));
    }
    return { ok: false, code };
  }
  log(`  [${name}] OK ${code.length} -> ${out.length}  ${JSON.stringify(stats)}`);
  return { ok: true, code: out, stats };
}

// ---------------------------------------------------------------- 池解析
function collectPools(ast) {
  const names = new Set();
  traverse(ast, {
    VariableDeclarator(p) {
      const i = p.node.init;
      if (t.isArrayExpression(i) && i.elements.length === 1
          && t.isIdentifier(i.elements[0], { name: 'arguments' })
          && t.isIdentifier(p.node.id)) names.add(p.node.id.name);
    },
    AssignmentExpression(p) {
      const r = p.node.right, l = p.node.left;
      if (t.isArrayExpression(r) && r.elements.length === 1
          && t.isIdentifier(r.elements[0], { name: 'arguments' })
          && t.isIdentifier(l)) names.add(l.name);
    },
  });

  const litOf = (n) => {
    if (t.isStringLiteral(n)) return t.stringLiteral(n.value);
    if (t.isNumericLiteral(n)) return t.numericLiteral(n.value);
    if (t.isBooleanLiteral(n)) return t.booleanLiteral(n.value);
    if (t.isNullLiteral(n)) return t.nullLiteral();
    return null;
  };

  const values = new Map();
  for (const n of names) values.set(n, new Map());

  // 多轮展开（链可能引用未定义的）
  const assigns = [];
  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left, R = p.node.right;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!names.has(L.object.name) || !t.isNumericLiteral(L.property)) return;
      assigns.push({ nm: L.object.name, idx: L.property.value,
                     op: p.node.operator, right: R.node || R });
    },
  });

  for (let round = 0; round < 8; round++) {
    let prog = false;
    for (const a of assigns) {
      const m = values.get(a.nm);
      if (a.op === '=') {
        const lit = litOf(a.right);
        if (lit) { m.set(a.idx, lit); prog = true; }
      } else if (a.op === '+=') {
        const R = a.right;
        if (t.isMemberExpression(R) && t.isIdentifier(R.object, { name: a.nm })
            && t.isNumericLiteral(R.property)) {
          const src = m.get(R.property.value);
          const prev = m.get(a.idx);
          if (src) {
            if (!prev) { m.set(a.idx, t.cloneNode(src, true)); prog = true; }
            else if (t.isStringLiteral(prev) && t.isStringLiteral(src)) {
              m.set(a.idx, t.stringLiteral(prev.value + src.value)); prog = true;
            } else if (t.isNumericLiteral(prev) && t.isNumericLiteral(src)) {
              m.set(a.idx, t.numericLiteral(prev.value + src.value)); prog = true;
            }
          }
        }
      }
    }
    if (!prog) break;
  }
  return { names, values };
}

/** 只内联"非赋值目标"的池读取（含 for/switch 里的值） */
function inlineAllReads(ast) {
  const { names, values } = collectPools(ast);
  if (!names.size) return { pools: 0, replaced: 0 };

  let rep = 0;
  traverse(ast, {
    MemberExpression(p) {
      const { object, property } = p.node;
      if (!t.isIdentifier(object) || !names.has(object.name)) return;
      if (!t.isNumericLiteral(property)) return;
      const par = p.parent;
      if (t.isAssignmentExpression(par) && par.left === p.node) return;
      if (t.isUpdateExpression(par)) return;
      if (t.isUnaryExpression(par) && par.operator === 'delete') return;

      const lit = values.get(object.name).get(property.value);
      if (lit) { p.replaceWith(t.cloneNode(lit, true)); rep++; }
    },
  });

  let total = 0;
  for (const m of values.values()) total += m.size;
  return { pools: names.size, values: total, replaced: rep };
}

/** 展平状态机（此时 for/switch 里的值应该已是数字） */
function flatten(ast) {
  const key = (node) => {
    if (t.isIdentifier(node)) return node.name;
    if (t.isMemberExpression(node) && t.isIdentifier(node.object)
        && t.isNumericLiteral(node.property)) {
      return `${node.object.name}[${node.property.value}]`;
    }
    return null;
  };
  const numOf = (node) => (t.isNumericLiteral(node) ? node.value : null);

  let count = 0;
  for (let round = 0; round < 300; round++) {
    let found = null;
    traverse(ast, {
      ForStatement(p) {
        if (found) return;
        const { init, test, body } = p.node;
        if (!test || !t.isBinaryExpression(test)) return;
        if (!['!==', '!='].includes(test.operator)) return;

        const stmts = t.isBlockStatement(body) ? body.body : [body];
        if (stmts.length !== 1) return;
        const sw = stmts[0];
        if (!t.isSwitchStatement(sw)) return;

        const discKey = key(sw.discriminant);
        const lKey = key(test.left);
        if (!discKey || discKey !== lKey) return;

        const exitV = numOf(test.right);
        if (exitV === null) return;

        const cases = new Map();
        for (const c of sw.cases) {
          const v = numOf(c.test);
          if (v !== null) cases.set(v, c.consequent);
        }
        if (cases.size < 2) return;

        // ---- 找初值：init 优先，否则向前回溯同作用域的最后一次赋值
        let cur = null;
        if (init) {
          if (t.isVariableDeclaration(init) && init.declarations.length === 1) {
            cur = numOf(init.declarations[0].init);
          } else if (t.isAssignmentExpression(init)) {
            cur = numOf(init.right);
          }
        }
        if (cur === null) {
          // 回溯：在 for 之前、同一函数/块作用域内，找 X = <num> 的最后一次
          let shadow = null;
          const stmtPath = p.getStatementParent() || p;
          const scopeBody = stmtPath.parent && t.isBlockStatement(stmtPath.parent)
            ? stmtPath.parent.body : null;
          const siblings = scopeBody || [];
          const idxInBlock = siblings.indexOf(stmtPath.node);
          if (idxInBlock >= 0) {
            for (let i = idxInBlock - 1; i >= 0; i--) {
              const s = siblings[i];
              if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
                const a = s.expression;
                if (a.operator === '=' && key(a.left) === discKey) {
                  const v = numOf(a.right);
                  if (v !== null) { shadow = v; }
                }
              } else if (t.isVariableDeclaration(s)) {
                for (const d of s.declarations) {
                  if (t.isIdentifier(d.id) && d.id.name === discKey) {
                    const v = numOf(d.init);
                    if (v !== null) shadow = v;
                  }
                }
              }
              if (shadow !== null) break;
            }
          }
          cur = shadow;
        }
        if (cur === null) return;

        found = { path: p, discKey, exitV, cases, cur };
      },
    });
    if (!found) break;

    const { path: fp, discKey, exitV, cases, cur: start } = found;

    // 沿转移走
    const order = [];
    const seen = new Set();
    let cur = start;
    while (cur !== null && cur !== exitV && !seen.has(cur) && cases.has(cur)) {
      seen.add(cur);
      order.push(cur);
      let next = null;
      for (const s of cases.get(cur)) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && key(a.left) === discKey) {
            const v = numOf(a.right);
            if (v !== null) next = v;
          }
        }
        // 也支持 X = 条件 ? A : B（取真分支，保守）
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && key(a.left) === discKey
              && t.isConditionalExpression(a.right)) {
            const v = numOf(a.right.consequent);
            if (v !== null && next === null) next = v;
          }
        }
      }
      cur = next;
    }
    if (!order.length) break;

    // 拼接（去掉状态转移和 break）
    const out = [];
    for (const k of order) {
      for (const s of cases.get(k)) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && key(a.left) === discKey) {
            if (numOf(a.right) !== null || t.isConditionalExpression(a.right)) continue;
          }
        }
        if (t.isBreakStatement(s)) continue;
        out.push(s);
      }
    }
    fp.replaceWith(t.blockStatement(out));
    count++;
  }
  return { flattened: count };
}

/** 清理池赋值（展平完之后） */
function cleanupPoolAssigns(ast) {
  const { names } = collectPools(ast);
  if (!names.size) return { removed: 0 };
  let rem = 0;
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e)) return;
      const L = e.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!names.has(L.object.name) || !t.isNumericLiteral(L.property)) return;
      p.remove(); rem++;
    },
    VariableDeclarator(p) {
      const i = p.node.init;
      if (t.isArrayExpression(i) && i.elements.length === 1
          && t.isIdentifier(i.elements[0], { name: 'arguments' })) {
        // 保留声明（可能被引用）
      }
    },
  });
  return { removed: rem };
}

function passAntidebug(ast) {
  let n = 0;
  traverse(ast, {
    DebuggerStatement(p) { p.remove(); n++; },
  });
  return { debuggerRemoved: n };
}

function passOutbound(ast) {
  const PAT = ['notification.jscrambler.com', 'jscrambler.com/v2',
               '/webservice/event/', 'googletagmanager.com',
               'google-analytics.com'];
  const victims = [];
  const srcOf = (node) => {
    try { const r = generate(node, { comments: false, compact: true });
          return r && r.code ? r.code : ''; } catch (e) { return ''; }
  };
  traverse(ast, {
    CallExpression(p) { const s = srcOf(p.node);
      const h = PAT.find(x => s.includes(x)); if (h) victims.push({p, h, s: s.slice(0,70)}); },
    NewExpression(p) { const s = srcOf(p.node);
      const h = PAT.find(x => s.includes(x)); if (h) victims.push({p, h, s: s.slice(0,70)}); },
  });
  const removed = [];
  for (const v of victims) {
    try { v.p.replaceWith(t.unaryExpression('void', t.numericLiteral(0)));
          removed.push({ kind: v.h, snippet: v.s }); } catch (e) {}
  }
  return { removed };
}

// ---------------------------------------------------------------- main
function main() {
  const [inp, outp] = process.argv.slice(2);
  if (!inp || !outp) { console.error('用法: node ast_pipeline2.js <in> <out>'); process.exit(2); }

  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars`);

  let code = raw;
  const report = {};

  // 1. 先内联所有池读取（含状态值 / case 标签）
  let r = tryStep('inline-reads', code, inlineAllReads);
  report['inline-reads'] = r.stats || {};
  if (r.ok) code = r.code;

  // 2. 展平（此时值已是数字）
  r = tryStep('flatten', code, flatten);
  report.flatten = r.stats || {};
  if (r.ok) code = r.code;

  // 3. 清理池赋值
  r = tryStep('cleanup', code, cleanupPoolAssigns);
  report.cleanup = r.stats || {};
  if (r.ok) code = r.code;

  // 4. 反调试 / 上报
  r = tryStep('antidebug', code, passAntidebug);
  report.antidebug = r.stats || {};
  if (r.ok) code = r.code;

  r = tryStep('outbound', code, passOutbound);
  report.outbound = r.stats || {};
  if (r.ok) code = r.code;

  try { parse(code); log('最终语法 OK'); }
  catch (e) { log('最终语法 FAIL: ' + e.message); process.exit(1); }

  fs.writeFileSync(outp, code, 'utf8');
  log(`已写 ${outp}  ${code.length} chars`);
  log('report: ' + JSON.stringify(report));
}

main();
