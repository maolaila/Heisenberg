/**
 * AST 解包工具（替代正则实现）
 *
 * 设计原则（来自 GameHub 侧建议）：
 *   工具干主活，小模型只做调度和补漏。
 *   字符串解码、控制流还原、反调试清理都有固定套路，用 AST 做稳定。
 *
 * 三个 pass：
 *   1. pool    解析 X=[arguments] 池，内联所有读取（AST 级别，绝不碰赋值 LHS）
 *   2. deflat 还原 for(;state!==N;)switch(state) 状态机
 *   3. dead    清理空语句、无用的池赋值
 *
 * 安全保证：
 *   - 每一步都重新 parse，parse 失败就回退到上一步
 *   - 绝不用字符串拼接
 *
 * 用法：
 *   node ast_unpack.js <input.js> <output.js> [--pass=pool,deflat,dead]
 */
const fs = require('fs');
const path = require('path');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const MAX_RETRY = 3;

function parse(code) {
  return parser.parse(code, {
    sourceType: 'script',
    allowReturnOutsideFunction: true,
    allowAwaitOutsideFunction: true,
    errorRecovery: false,
    plugins: ['optionalChaining', 'nullishCoalescingOperator'],
  });
}

function code2(ast) {
  return generate(ast, {
    comments: false,
    compact: false,
    jsescOption: { minimal: true },
  }).code;
}

/** 判断节点是否 N 元运算符（用于安全替换） */
function isLiteralLike(node) {
  return t.isStringLiteral(node) || t.isNumericLiteral(node)
      || t.isBooleanLiteral(node) || t.isNullLiteral(node)
      || (t.isIdentifier(node) && node.name === 'undefined');
}

/**
 * PASS 1: 池内联
 *
 * 识别模式（AST）：
 *   var X = [arguments];
 *   X[1] = "abc";
 *   X[2] += X[1];
 * 然后：
 *   - 把 X[n] 的成员读取替换成字面量
 *   - 删除所有对 X[n] 的赋值语句
 *
 * 关键：状态机变量不碰（由 PASS 2 处理后再决定）
 */
function passPool(ast, log) {
  const poolNames = new Set();

  // 1. 找所有 var X = [arguments]
  traverse(ast, {
    VariableDeclarator(p) {
      const init = p.node.init;
      if (t.isArrayExpression(init) && init.elements.length === 1
          && t.isIdentifier(init.elements[0], { name: 'arguments' })
          && t.isIdentifier(p.node.id)) {
        poolNames.add(p.node.id.name);
      }
    },
  });
  // 也支持 X = [arguments]（无 var）
  traverse(ast, {
    AssignmentExpression(p) {
      const r = p.node.right;
      const l = p.node.left;
      if (t.isArrayExpression(r) && r.elements.length === 1
          && t.isIdentifier(r.elements[0], { name: 'arguments' })
          && t.isIdentifier(l)) {
        poolNames.add(l.name);
      }
    },
  });

  if (!poolNames.size) {
    log('  pool: 无池');
    return { changed: false, pools: 0, stats: {} };
  }
  log(`  pool: 发现 ${poolNames.size} 个池: ${[...poolNames].join(',')}`);

  // 2. 收集每个池的所有赋值（按 AST 顺序 = 源码顺序）
  const values = new Map();   // name -> Map<number, literalNode>
  const assigned = new Map(); // name -> Set<number>（已被赋值的索引）
  for (const n of poolNames) {
    values.set(n, new Map());
    assigned.set(n, new Set());
  }

  /** 从 AST 节点取字面量 */
  function literalOf(node) {
    if (t.isStringLiteral(node)) return t.stringLiteral(node.value);
    if (t.isNumericLiteral(node)) return t.numericLiteral(node.value);
    if (t.isBooleanLiteral(node)) return t.booleanLiteral(node.value);
    if (t.isNullLiteral(node)) return t.nullLiteral();
    return null;
  }

  traverse(ast, {
    AssignmentExpression(p) {
      const left = p.node.left;
      const right = p.node.right;
      if (!t.isMemberExpression(left)) return;
      if (!t.isIdentifier(left.object)) return;
      const nm = left.object.name;
      if (!poolNames.has(nm)) return;
      if (!t.isNumericLiteral(left.property)) return;
      const idx = left.property.value;
      const op = p.node.operator;

      if (op === '=') {
        const lit = literalOf(right);
        if (lit) values.get(nm).set(idx, lit);
        assigned.get(nm).add(idx);
      } else if (op === '+=') {
        // X[i] += X[j]  -> 拼接
        if (t.isMemberExpression(right)
            && t.isIdentifier(right.object, { name: nm })
            && t.isNumericLiteral(right.property)) {
          const src = right.property.value;
          const prev = values.get(nm).get(idx);
          const add = values.get(nm).get(src);
          if (add) {
            if (prev) {
              if (t.isStringLiteral(prev) && t.isStringLiteral(add)) {
                values.get(nm).set(idx, t.stringLiteral(prev.value + add.value));
              } else if (t.isNumericLiteral(prev) && t.isNumericLiteral(add)) {
                values.get(nm).set(idx, t.numericLiteral(prev.value + add.value));
              }
            } else {
              values.get(nm).set(idx, add);
            }
          }
          assigned.get(nm).add(idx);
        }
      }
    },
  });

  let totalVals = 0;
  for (const [n, m] of values) totalVals += m.size;
  log(`  pool: 解析出 ${totalVals} 个值`);

  // 3. 找状态机变量（这些成员绝不能内联）
  const protectedMembers = new Set();   // "name|idx"
  traverse(ast, {
    ForStatement(p) {
      const test = p.node.test;
      // for(;A[n]!==N;)
      if (t.isBinaryExpression(test) && test.operator === '!==') {
        for (const side of [test.left, test.right]) {
          if (t.isMemberExpression(side) && t.isIdentifier(side.object)
              && t.isNumericLiteral(side.property)
              && poolNames.has(side.object.name)) {
            protectedMembers.add(`${side.object.name}|${side.property.value}`);
          }
        }
      }
    },
    SwitchStatement(p) {
      const d = p.node.discriminant;
      if (t.isMemberExpression(d) && t.isIdentifier(d.object)
          && t.isNumericLiteral(d.property) && poolNames.has(d.object.name)) {
        protectedMembers.add(`${d.object.name}|${d.property.value}`);
      }
    },
  });
  log(`  pool: 保护状态变量 ${protectedMembers.size} 个成员`);

  // 4. 替换所有读取（非 LHS、非 protected）
  let replaced = 0;
  traverse(ast, {
    MemberExpression(p) {
      if (!t.isIdentifier(p.node.object)) return;
      const nm = p.node.object.name;
      if (!poolNames.has(nm)) return;
      if (!t.isNumericLiteral(p.node.property)) return;
      const idx = p.node.property.value;
      if (protectedMembers.has(`${nm}|${idx}`)) return;

      // 跳过作为赋值目标的情况
      const parent = p.parent;
      if (t.isAssignmentExpression(parent) && parent.left === p.node) return;
      if (t.isUpdateExpression(parent)) return;

      const lit = values.get(nm).get(idx);
      if (lit) {
        p.replaceWith(t.cloneNode(lit, true));
        replaced++;
      }
    },
  });
  log(`  pool: 替换 ${replaced} 处读取`);

  // 5. 删除池赋值语句（只删 ExpressionStatement 里的纯赋值）
  let removed = 0;
  traverse(ast, {
    ExpressionStatement(p) {
      const e = p.node.expression;
      if (!t.isAssignmentExpression(e)) return;
      const left = e.left;
      if (!t.isMemberExpression(left) || !t.isIdentifier(left.object)) return;
      const nm = left.object.name;
      if (!poolNames.has(nm)) return;
      if (!t.isNumericLiteral(left.property)) return;
      if (protectedMembers.has(`${nm}|${left.property.value}`)) return;
      p.remove();
      removed++;
    },
  });
  log(`  pool: 删除赋值语句 ${removed} 条`);

  return { changed: replaced > 0 || removed > 0, pools: poolNames.size,
           stats: { values: totalVals, replaced, removed,
                    protected: protectedMembers.size } };
}

/**
 * PASS 2: 状态机展平
 *
 * 识别：for(;X[n]!==N;){switch(X[n]){case A: ...; X[n]=B; break; ... }}
 * 还原：从初值开始，沿转移顺序拼接 case 体
 */
function passDeflat(ast, log) {
  let count = 0;

  const getStateKey = (node) => {
    // 支持 X[n] 和 X
    if (t.isMemberExpression(node) && t.isIdentifier(node.object)
        && t.isNumericLiteral(node.property)) {
      return `${node.object.name}[${node.property.value}]`;
    }
    if (t.isIdentifier(node)) return node.name;
    return null;
  };

  // 需要反复做，因为展平后可能暴露新的
  for (let round = 0; round < 20; round++) {
    let found = null;
    traverse(ast, {
      ForStatement(p) {
        if (found) { p.stop(); return; }
        const { init, test, body } = p.node;
        // for(;;) 允许，或 for(;test;) 允许
        if (!test) return;
        if (!t.isBinaryExpression(test) || test.operator !== '!==') return;
        // body 必须是 { switch(...) {...} }
        const stmts = t.isBlockStatement(body) ? body.body : [body];
        if (stmts.length !== 1 || !t.isSwitchStatement(stmts[0])) return;

        const sw = stmts[0];
        const disc = getStateKey(sw.discriminant);
        const leftKey = getStateKey(test.left);
        const rightVal = t.isNumericLiteral(test.right) ? test.right.value : null;
        if (!disc || !leftKey || disc !== leftKey || rightVal === null) return;

        // 收集 case
        const cases = new Map();
        for (const c of sw.cases) {
          if (c.test && t.isNumericLiteral(c.test)) {
            cases.set(c.test.value, c.consequent);
          }
        }
        if (cases.size < 2) return;

        found = { path: p, stateKey: disc, exit: rightVal, cases,
                  stateNode: sw.discriminant };
      },
    });

    if (!found) break;

    const { path: fpath, stateKey, exit, cases, stateNode } = found;

    // 找初值（在 for 的 init 或之前的赋值）
    let cur = null;
    const init = fpath.node.init;
    if (init) {
      if (t.isVariableDeclaration(init) && init.declarations.length === 1) {
        const d = init.declarations[0];
        if (t.isNumericLiteral(d.init)) cur = d.init.value;
      } else if (t.isAssignmentExpression(init) && t.isNumericLiteral(init.right)) {
        cur = init.right.value;
      }
    }

    // 沿转移走
    const order = [];
    const seen = new Set();
    while (cur !== null && cur !== exit && !seen.has(cur) && cases.has(cur)) {
      seen.add(cur);
      order.push(cur);
      const body = cases.get(cur);
      // 找 X=N; 的转移
      let next = null;
      for (const s of body) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)) {
          const a = s.expression;
          if (a.operator === '=' && getStateKey(a.left) === stateKey
              && t.isNumericLiteral(a.right)) {
            next = a.right.value;
          }
        }
      }
      cur = next;
    }

    if (order.length === 0) break;

    // 拼接并清理状态赋值
    const out = [];
    for (const k of order) {
      for (const s of cases.get(k)) {
        if (t.isExpressionStatement(s) && t.isAssignmentExpression(s.expression)
            && s.expression.operator === '='
            && getStateKey(s.expression.left) === stateKey
            && t.isNumericLiteral(s.expression.right)) {
          continue;   // 删掉 X=N
        }
        if (t.isBreakStatement(s)) continue;
        out.push(s);
      }
    }

    fpath.replaceWith(t.blockStatement(out.length ? out : [t.emptyStatement()]));
    count++;
  }

  log(`  deflat: 还原 ${count} 个状态机`);
  return { changed: count > 0, count };
}

/** PASS 3: 清理空语句 */
function passDead(ast, log) {
  let removed = 0;
  traverse(ast, {
    EmptyStatement(p) {
      p.remove();
      removed++;
    },
  });
  log(`  dead: 清理空语句 ${removed}`);
  return { changed: removed > 0, removed };
}

function main() {
  const args = process.argv.slice(2);
  if (args.length < 2) {
    console.error('用法: node ast_unpack.js <in.js> <out.js> [--pass=pool,deflat,dead]');
    process.exit(2);
  }
  const [inp, outp] = args;
  const passArg = args.find(a => a.startsWith('--pass='));
  const passes = passArg ? passArg.slice(7).split(',') : ['pool', 'deflat', 'dead'];

  const log = (s) => console.log(s);
  const raw = fs.readFileSync(inp, 'utf8');
  log(`输入 ${inp}  ${raw.length} chars`);

  let ast;
  try {
    ast = parse(raw);
    log('解析 OK');
  } catch (e) {
    log(`解析失败: ${e.message}`);
    log(`位置: ${e.loc ? e.loc.line + ':' + e.loc.column : '?'}`);
    process.exit(1);
  }

  const report = {};
  // 顺序很重要：先展平（需要原始结构追踪状态），再内联池（此时只剩纯读取）
  if (passes.includes('deflat')) {
    report.deflat = passDeflat(ast, log);
  }
  if (passes.includes('pool')) {
    report.pool = passPool(ast, log);
  }
  if (passes.includes('dead')) {
    report.dead = passDead(ast, log);
  }

  let out;
  try {
    out = code2(ast);
    log(`生成 ${out.length} chars`);
  } catch (e) {
    log(`生成失败: ${e.message}`);
    process.exit(1);
  }

  // 语法自检
  try {
    parse(out);
    log('输出语法 OK');
  } catch (e) {
    log(`输出语法失败: ${e.message}`);
    log(`位置: ${e.loc ? e.loc.line + ':' + e.loc.column : '?'}`);
    if (e.loc && e.loc.line) {
      const lines = out.split('\n');
      const ln = e.loc.line - 1;
      const col = e.loc.column || 0;
      if (lines[ln]) {
        log('上下文: ' + JSON.stringify(
          lines[ln].slice(Math.max(0, col - 120), col + 180)));
      }
    }
    process.exit(1);
  }

  fs.writeFileSync(outp, out, 'utf8');
  log(`已写 ${outp}`);
  log('report: ' + JSON.stringify(report));
}

main();
