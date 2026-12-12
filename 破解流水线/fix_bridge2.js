/**
 * fix_bridge2.js: 按 claude 的方案重写 bridge。
 *
 * claude 的要点：
 *   1. 用 uncurry 得到"去柯里化原生"：Function.prototype.bind.bind(Function.prototype.call)
 *      => NS.reduce(arr, fn, init) 等价于 Array.prototype.reduce.call(arr, fn, init)
 *   2. 每个实例键显式指定唯一宿主，绝不运行时扫描（否则 concat/slice/indexOf 会落错）
 *   3. 零参数也要带 receiver 执行（原方案的 if(arguments.length===0) return m 是 bug）
 *   4. 赋值一次，不用每次访问都 new closure 的 getter
 *
 * 修正点：
 *   - getter 只用于"实例键"（需要按调用形态分派）
 *   - 静态键直接赋 value
 *   - 实例键返回 uncurried 函数，调用约定天然正确
 *
 * 用法: node fix_bridge2.js <in> <out>
 */
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_bridge2.js <in> <out>'); process.exit(2); }

const KEYMAP = JSON.parse(fs.readFileSync('D:\\bxs495b\\tools\\apkeys.json', 'utf8'));
const keys = Object.keys(KEYMAP);
const protoKeys = keys.filter(k => String(KEYMAP[k]) === '1');
console.log(`apkeys: ${keys.length} keys, ${protoKeys.length} proto=1`);
console.log('proto keys:', protoKeys.join(','));

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 定位旧 bridge
const anchor = '})();\nL6hQW[201298]';
const ai = s.indexOf(anchor);
if (ai < 0) { console.log('找不到 anchor'); process.exit(1); }
console.log('旧 bridge 长度 =', ai + 5);

// 显式的实例键归属表（claude 要求：一个键一个明确宿主）
// 用 proto 标记 + 名字推断，构建时固定下来
const INST_OWNER = {
  reduce: 'Array.prototype', reduceRight: 'Array.prototype', forEach: 'Array.prototype',
  map: 'Array.prototype', filter: 'Array.prototype', some: 'Array.prototype',
  every: 'Array.prototype', find: 'Array.prototype', findIndex: 'Array.prototype',
  includes: 'Array.prototype', indexOf: 'Array.prototype', lastIndexOf: 'Array.prototype',
  join: 'Array.prototype', concat: 'Array.prototype', slice: 'Array.prototype',
  splice: 'Array.prototype', push: 'Array.prototype', pop: 'Array.prototype',
  shift: 'Array.prototype', unshift: 'Array.prototype', reverse: 'Array.prototype',
  sort: 'Array.prototype',
  exec: 'RegExp.prototype', test: 'RegExp.prototype',
  getTimezoneOffset: 'Date.prototype',
  toLowerCase: 'String.prototype', toUpperCase: 'String.prototype',
  charCodeAt: 'String.prototype', substring: 'String.prototype', substr: 'String.prototype',
  split: 'String.prototype', trim: 'String.prototype', replace: 'String.prototype',
  match: 'String.prototype', search: 'String.prototype',
  apply: 'Function.prototype', call: 'Function.prototype',
};

const NEW = `(function(){try{
var G=(function(){try{return window;}catch(e){return this;}})();
var UNC=(Function.prototype.bind.bind(Function.prototype.call));
var OWN=${JSON.stringify(INST_OWNER)};
function _host(k){try{var H=[String,Array,Number,Boolean,Object,Math,JSON,Date,Function,RegExp,
Reflect,Proxy,Symbol,Map,Set,WeakMap,WeakSet,Promise,Error,ArrayBuffer,DataView,Uint8Array];
for(var i=0;i<H.length;i++){try{if(H[i]&&typeof H[i][k]==="function")return H[i];}catch(_){}}}catch(_){}return null;}
function _owner(name){
  try{var p=name.split('.');
  for(var i=0;i<p.length;i++){G=G[p[i]];}
  return G;}catch(e){return null;}
}
var KM=${JSON.stringify(KEYMAP)};
var keys=Object.keys(KM);
for(var n=0;n<keys.length;n++){(function(k,isProto){try{
if(Object.prototype.hasOwnProperty.call(L6hQW,k))return;
var ov=OWN[k];
if(isProto&&ov){
  var ho=_owner(ov);
  if(ho&&typeof ho[k]==="function"){
    // 去柯里化原生：调用约定 NS[k](recv,...) === ho[k].call(recv,...)
    var fn=UNC(ho[k]);
    Object.defineProperty(L6hQW,k,{configurable:true,enumerable:false,value:fn,writable:true});
    return;
  }
}
// 非实例键 或 找不到宿主：静态值（赋值一次）
var h=_host(k);
var v=h?h[k]:undefined;
if(typeof v==="function"){
  // 静态方法：包一层，先试 host 调用，失败再按 receiver
  var wf=function(){try{return v.apply(h,arguments);}catch(_e){return v.apply(arguments[0],Array.prototype.slice.call(arguments,1));}};
  Object.defineProperty(L6hQW,k,{configurable:true,enumerable:false,value:wf,writable:true});
}else{
  Object.defineProperty(L6hQW,k,{configurable:true,enumerable:false,value:v,writable:true});
}
}catch(_e){}})(keys[n],String(KM[keys[n]]==="1"));}
}catch(e){}})();
`;

s = NEW + s.slice(ai + 5);

try { new vm.Script('(function(){' + s + '\n})'); console.log('语法 OK'); }
catch (e) { console.log('语法 FAIL: ' + e.message); process.exit(1); }

fs.writeFileSync(outp, s, 'utf8');
console.log(`写出 ${outp}  ${before} -> ${s.length} chars`);
const chk = fs.readFileSync(outp, 'utf8');
console.log('含 UNC=', chk.includes('var UNC='), ' 含 OWN=', chk.includes('var OWN='));
