/**
 * AST 解包 v3：按云端专家建议加固
 *
 * 关键改动：
 *   1. 展平增加【安全检查】（11 条边界条件），不安全就保留分发器
 *   2. 新增【删死代码】pass（云端说是最大的体积来源）
 *   3. 共享后继检测（避免体积暴涨）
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

function gen(ast, opts = {}) {
  return generate(ast, Object.assign({
    comments: false,
    compact: false,
    jsescOption: { minimal: true },
  }, opts)).code;
}

function tryStep(name, code, fn) {
  let ast;
  try { ast = parse(code); }
  catch (e) { log(`  [${name}] 输入解析失败: ${e.message}`); return { ok: false, code }; }
  let stats;
  try { stats = fn(ast) || {}; }
  catch (e) { log(`  [${name}] 异常: ${e.message}`); return { ok: false, code }; }
  let out;
  try { out = gen(ast); }
  catch (e) { log(`  [${name}] 生成失败: ${e.message}`); return { ok: false, code }; }
  try { parse(out); }
  catch (e) {
    log(`  [${name}] 输出语法失败: ${e.message}`);
    return { ok: false, code };
  }
  log(`  [${name}] OK ${code.length} -> ${out.length}  ${JSON.stringify(stats)}`);
  return { ok: true, code: out, stats };
}

// ============================================================ 池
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
  const assigns = [];
  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left, R = p.node.right;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!names.has(L.object.name) || !t.isNumericLiteral(L.property)) return;
      assigns.push({ nm: L.object.name, idx: L.property.value,
                     op: p.node.operator, right: R });
    },
  });
  for (let r = 0; r < 8; r++) {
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

function inlineReads(ast) {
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
      const lit = values.get(object.name).get(property.value);
      if (lit) { p.replaceWith(t.cloneNode(lit, true)); rep++; }
    },
  });
  let total = 0;
  for (const m of values.values()) total += m.size;
  return { pools: names.size, values: total, replaced: rep };
}

// ============================================================ 展平（带安全检查）
function flatten(ast) {
  const key = (n) => {
    if (t.isIdentifier(n)) return n.name;
    if (t.isMemberExpression(n) && t.isIdentifier(n.object)
        && t.isNumericLiteral(n.property)) return `${n.object.name}[${n.property.value}]`;
    return null;
  };
  const numOf = (n) => (t.isNumericLiteral(n) ? n.value : null);

  const stats = { flattened: 0, skipped_computed: 0, skipped_cycle: 0,
                  skipped_break: 0, skipped_shared: 0, skipped_nodefault: 0 };

  for (let round = 0; round < 400; round++) {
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
        const discKey = key(sw.discriminant);
        if (!discKey || discKey !== key(test.left)) return;
        const exitV = numOf(test.right);
        if (exitV === null) return;

        const cases = new Map();
        for (const c of sw.cases) {
          const v = numOf(c.test);
          if (v !== null) cases.set(v, c.consequent);
        }
        if (cases.size < 2) return;

        // --- 安全检查 1: 只拒 continue 和"非末尾"的 break
        //     case 体末尾的 break 是 switch 正常语法，必须允许
        for (const [_, body] of cases) {
          for (let bi = 0; bi < body.length; bi++) {
            const s = body[bi];
            if (t.isContinueStatement(s)) {
              stats.skipped_break++;
              return;
            }
            if (t.isBreakStatement(s)) {
              // 只允许最后一个（switch 的正常 break）
              if (bi !== body.length - 1) {
                stats.skipped_break++;
                return;
              }
            }
          }
        }

        // --- 安全检查 2: 计算转移
        for (const [_, body] of cases) {
          for (const s of body) {
            if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
              const a = s.expression;
              if (key(a.left) === discKey && a.operator === '=') {
                if (numOf(a.right) === null && !t.isConditionalExpression(a.right)) {
                  stats.skipped_computed++;
                  return;
                }
              }
            }
          }
        }

        // --- 找初值
        let cur = null;
        if (init) {
          if (t.isVariableDeclaration(init) && init.declarations.length === 1) {
            cur = numOf(init.declarations[0].init);
          } else if (t.isAssignmentExpression(init)) {
            cur = numOf(init.right);
          }
        }
        if (cur === null) {
          let shadow = null;
          const sp = p.getStatementParent() || p;
          const parent = sp.parent;
          const siblings = parent && t.isBlockStatement(parent) ? parent.body : [];
          const ci = siblings.indexOf(sp.node);
          if (ci >= 0) {
            for (let i = ci - 1; i >= 0; i--) {
              const s = siblings[i];
              if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
                const a = s.expression;
                if (a.operator === '=' && key(a.left) === discKey) {
                  const v = numOf(a.right);
                  if (v !== null) { shadow = v; break; }
                }
              } else if (t.isVariableDeclaration(s)) {
                let hit = false;
                for (const d of s.declarations) {
                  if (t.isIdentifier(d.id) && d.id.name === discKey) {
                    const v = numOf(d.init);
                    if (v !== null) { shadow = v; hit = true; }
                  }
                }
                if (hit) break;
              }
            }
          }
          cur = shadow;
        }
        if (cur === null) return;

        // --- 走转移，检测环 / 共享后继
        const order = [];
        const seen = new Set();
        const succCount = new Map();
        let c2 = cur;
        let steps = 0;
        while (c2 !== null && c2 !== exitV && !seen.has(c2) && cases.has(c2)) {
          seen.add(c2);
          order.push(c2);
          let next = null;
          for (const s of cases.get(c2)) {
            if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
              const a = s.expression;
              if (a.operator === '=' && key(a.left) === discKey) {
                let v = numOf(a.right);
                if (v === null && t.isConditionalExpression(a.right)) {
                  v = numOf(a.right.consequent);
                }
                if (v !== null) next = v;
              }
            }
          }
          if (next !== null) succCount.set(next, (succCount.get(next) || 0) + 1);
          c2 = next;
          if (++steps > 2000) { stats.skipped_cycle++; return; }
        }
        if (!order.length) return;

        // --- 安全检查 3: 共享后继（体积风险）
        const shared = [...succCount.entries()].filter(([k, v]) => v > 1);
        if (shared.length > 0 && order.length > 20) {
          stats.skipped_shared++;
          return;
        }

        found = { path: p, discKey, exitV, cases, order };
      },
    });
    if (!found) break;

    const { path: fp, discKey, exitV, cases, order } = found;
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
    stats.flattened++;
  }
  return stats;
}

// ============================================================ 删死代码（云端建议 P0）
function removeDead(ast) {
  let removed = 0;

  // 1. 删掉从未被引用的池声明（var X = [arguments]）
  const poolNames = new Set();
  traverse(ast, {
    VariableDeclarator(p) {
      const i = p.node.init;
      if (t.isArrayExpression(i) && i.elements.length === 1
          && t.isIdentifier(i.elements[0], { name: 'arguments' })
          && t.isIdentifier(p.node.id)) poolNames.add(p.node.id.name);
    },
  });

  for (const nm of poolNames) {
    let used = 0;
    traverse(ast, {
      MemberExpression(p) {
        if (t.isIdentifier(p.node.object, { name: nm })) used++;
      },
      Identifier(p) {
        if (p.node.name === nm) used++;
      },
    });
    // 若只出现在声明里（1 次 Identifier = 声明名），可删
    if (used <= 1) {
      traverse(ast, {
        VariableDeclarator(p) {
          const i = p.node.init;
          if (t.isIdentifier(p.node.id, { name: nm })
              && t.isArrayExpression(i) && i.elements.length === 1
              && t.isIdentifier(i.elements[0], { name: 'arguments' })) {
            try { p.remove(); removed++; } catch (e) {}
          }
        },
      });
    }
  }

  // 2. 删空语句
  traverse(ast, {
    EmptyStatement(p) { p.remove(); removed++; },
  });

  // 3. 删除声明外的池赋值残留
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e)) return;
      const L = e.left;
      if (!t.isMemberExpression(L) || !t.isIdentifier(L.object)) return;
      if (!poolNames.has(L.object.name) || !t.isNumericLiteral(L.property)) return;
      p.remove(); removed++;
    },
  });

  return { removed };
}

function passAntidebug(ast) {
  let n = 0;
  traverse(ast, { DebuggerStatement(p) { p.remove(); n++; } });
  return { debuggerRemoved: n };
}

function passOutbound(ast) {
  const PAT = ['notification.jscrambler.com', 'jscrambler.com/v2',
               '/webservice/event/', 'googletagmanager.com',
               'google-analytics.com'];
  const victims = [];
  const srcOf = (n) => { try { const r = generate(n, { compact: true }); return r.code || ''; } catch (e) { return ''; } };
  traverse(ast, {
    CallExpression(p) { const s = srcOf(p.node); const h = PAT.find(x => s.includes(x)); if (h) victims.push({p, h, s: s.slice(0,70)}); },
    NewExpression(p) { const s = srcOf(p.node); const h = PAT.find(x => s.includes(x)); if (h) victims.push({p, h, s: s.slice(0,70)}); },
  });
  const removed = [];
  for (const v of victims) {
    try { v.p.replaceWith(t.unaryExpression('void', t.numericLiteral(0))); removed.push({kind: v.h}); } catch (e) {}
  }
  return { removed };
}

// ============================================================ main
function main() {
  const [inp, outp] = process.argv.slice(2);
  if (!inp || !outp) { console.error('用法: node ast_pipeline3.js <in> <out>'); process.exit(2); }
  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars`);

  let code = raw;
  const report = {};
  const steps = [
    ['inline', inlineReads],
    ['flatten', flatten],
    ['dead', removeDead],
    ['antidebug', passAntidebug],
    ['outbound', passOutbound],
  ];
  for (const [name, fn] of steps) {
    const r = tryStep(name, code, fn);
    report[name] = r.stats || {};
    if (r.ok) code = r.code;
    else log(`  [${name}] 回退`);
  }

  try { parse(code); log('最终语法 OK'); }
  catch (e) { log('最终语法 FAIL: ' + e.message); process.exit(1); }

  fs.writeFileSync(outp, code, 'utf8');
  log(`已写 ${outp}  ${code.length} chars`);
  log('report: ' + JSON.stringify(report));
}

main();
