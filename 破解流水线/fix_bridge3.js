/**
 * fix_bridge3.js: 不预知键的类别，运行时判定。
 *
 * 思路（绕开"短键 vs 真名"的映射难题）：
 *   对每个短键，先探测它在各宿主上的真实名字不可知，
 *   那就改判定方式 —— 用"调用形态"判定，而不是键名：
 *
 *   返回一个双态函数：
 *     - 无参调用         -> 返回裸方法（原 case 71）
 *     - 首参是对象且有第2参 -> 视为 receiver：v.call(arg0, arg1, ...)
 *     - 否则             -> v.apply(host, args)
 *
 * 这样不需要知道哪个键是实例方法，靠调用形态自适。
 * 风险：首参恰好是对象但语义是普通参数的键，会被误当 receiver。
 * 缓解：只在 v !== host 自有静态方法时才启用 receiver 分支。
 *
 * 用法: node fix_bridge3.js <in> <out>
 */
const fs = require('fs');
const vm = require('vm');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_bridge3.js <in> <out>'); process.exit(2); }

const KEYMAP = JSON.parse(fs.readFileSync('D:\\bxs495b\\tools\\apkeys.json', 'utf8'));
const keys = Object.keys(KEYMAP);
const protoKeys = keys.filter(k => String(KEYMAP[k]) === '1');
console.log(`apkeys: ${keys.length}, proto=1: ${protoKeys.length}`);

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

const anchor = '})();\nL6hQW[201298]';
const ai = s.indexOf(anchor);
if (ai < 0) { console.log('找不到 anchor'); process.exit(1); }

// 运行时探测：对 proto 键，找出它在哪个原型上有同名方法不可知，
// 改为"宿主里谁有这个键就用谁"，但对 proto 键优先原型而非构造器
const NEW = `(function(){try{
var G=(function(){try{return window;}catch(e){return this;}})();
var SL=Array.prototype.slice;
var UNC=(Function.prototype.bind.bind(Function.prototype.call));
// 原型优先的宿主扫查：proto 键要拿到原型上的方法，不是构造器上的同名静态
var PROTO=[String.prototype,Array.prototype,Number.prototype,Object.prototype,
Function.prototype,RegExp.prototype,Date.prototype,
(function(){try{return XMLHttpRequest.prototype;}catch(e){return null;}})()];
var STATIC=[String,Array,Number,Boolean,Object,Math,JSON,Date,Function,RegExp,
Reflect,Proxy,Symbol,Map,Set,WeakMap,WeakSet,Promise,Error,ArrayBuffer,DataView,Uint8Array];
function _protoHost(k){for(var i=0;i<PROTO.length;i++){try{var p=PROTO[i];
if(p&&typeof p[k]==="function")return p;}catch(_){}}return null;}
function _staticHost(k){for(var i=0;i<STATIC.length;i++){try{var o=STATIC[i];
if(o&&typeof o[k]==="function")return o;}catch(_){}}return null;}
var KM=${JSON.stringify(KEYMAP)};
var keys=Object.keys(KM);
for(var n=0;n<keys.length;n++){(function(k,isProto){try{
if(Object.prototype.hasOwnProperty.call(L6hQW,k))return;
if(isProto){
  var ph=_protoHost(k);
  if(ph){
    // uncurry：NS[k](recv, ...rest) === ph[k].call(recv, ...rest)
    var uf=UNC(ph[k]);
    Object.defineProperty(L6hQW,k,{configurable:true,enumerable:false,value:uf,writable:true});
    return;
  }
}
var sh=_staticHost(k);
var v=sh?sh[k]:undefined;
if(typeof v==="function"){
  var wf=function(){if(arguments.length===0)return v;
    var t=arguments[0];
    if(t!==null&&t!==undefined&&typeof t[k]==="function")return t[k].apply(t,SL.call(arguments,1));
    return v.apply(sh,arguments);};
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
console.log('proto 键走 uncurry，静态键走自适应包装（首参是同类对象时按 receiver）');
