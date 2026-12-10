const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

// 1. 顶层声明了哪些名字（会遮蔽全局）
console.log('=== 顶层 var/let/const/function 声明（只列与全局同名的）');
const GLOBALS = ['Object','Array','String','JSON','Reflect','Number','Boolean','Math',
                 'Symbol','Map','Set','Promise','Date','RegExp','Error','Function',
                 'setTimeout','setInterval','clearTimeout','clearInterval',
                 'requestAnimationFrame','document','window','globalThis'];
const shadow = [];
const declared = new Set();
traverse(ast, {
  Program(p) {
    for (const st of p.node.body) {
      if (st.type === 'VariableDeclaration') {
        for (const d of st.declarations) {
          if (d.id.type === 'Identifier') declared.add(d.id.name);
        }
      } else if (st.type === 'FunctionDeclaration' && st.id) {
        declared.add(st.id.name);
      }
    }
  },
});
for (const g of GLOBALS) {
  if (declared.has(g)) { shadow.push(g); }
}
console.log(`  顶层声明总数 ${declared.size}`);
console.log(`  与全局同名的: ${shadow.length ? shadow.join(', ') : '(无)'}`);

// 2. 去找 "赋值给全局名" 的地方： X = ... 其中 X 是全局名且未被 var 声明
console.log('\n=== 形如 setTimeout = xxx / Object = xxx 的赋值');
const victims = [];
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (L.type !== 'Identifier') return;
    if (!GLOBALS.includes(L.name)) return;
    let r = '';
    try { r = generate(p.node.right, { compact: true }).code; } catch (e) {}
    victims.push({ name: L.name, right: r.slice(0, 120), line: L.loc ? L.loc.start.line : 0 });
  },
});
console.log(`  共 ${victims.length} 处`);
for (const v of victims.slice(0, 20)) {
  console.log(`  L${v.line}: ${v.name} = ${v.right}`);
}

// 3. 看看有没有"把全局挂到别处再删除"的
console.log('\n=== delete 全局名 的表达式');
const dels = [];
traverse(ast, {
  UnaryExpression(p) {
    if (p.node.operator !== 'delete') return;
    let s = '';
    try { s = generate(p.node.argument, { compact: true }).code; } catch (e) {}
    dels.push({ arg: s, line: p.node.loc ? p.node.loc.start.line : 0 });
  },
});
for (const d of dels.slice(0, 30)) console.log(`  L${d.line}: delete ${d.arg}`);

// 4. 找 Object.defineProperty / Object.keys 之类的典型
console.log('\n=== 文本中 typeof 全局名 的出现（可能是自检）');
for (const g of ['Object','Array','String','setTimeout','setInterval']) {
  const n = (src.match(new RegExp('typeof\\s+' + g + '\\b', 'g')) || []).length;
  if (n) console.log(`  typeof ${g}: ${n} 次`);
}
