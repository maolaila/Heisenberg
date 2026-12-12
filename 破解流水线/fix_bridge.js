/**
 * fix_bridge.js: 用完整 proto-aware bridge 替换 r50 里的简版 bridge。
 *
 * 问题（实测）：
 *   r50 的 bridge = 简版，get 永远 return m.apply(h, arguments)
 *   -> reduce 被 Array.prototype.reduce.apply(Array.prototype, ...) 调用
 *   -> "TypeError: object is not a function at Array.reduce"
 *
 * 正确逻辑（来自 build_render2.js 的设计，apkeys.json 的 proto 标记）：
 *   proto=0: W(args)            -> m.apply(host, args)
 *   proto=1: W(thisArg, ...rest) -> rest ? thisArg[k].apply(thisArg, rest)
 *                                  : m.apply(host, rest)
 *
 * 用法: node fix_bridge.js <in> <out>
 */
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_bridge.js <in> <out>'); process.exit(2); }

const KEYMAP = JSON.parse(fs.readFileSync('D:\\bxs495b\\tools\\apkeys.json', 'utf8'));
const nKeys = Object.keys(KEYMAP).length;
const nProto = Object.values(KEYMAP).filter(v => String(v) === '1').length;
console.log(`apkeys: ${nKeys} keys, ${nProto} proto=1`);

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 找到旧 bridge 的结尾：})();\n 紧接 L6hQW[201298]
const anchor = '})();\nL6hQW[201298]';
const ai = s.indexOf(anchor);
if (ai < 0) {
  console.log('找不到 anchor "})();\\nL6hQW[201298]"');
  process.exit(1);
}
console.log('旧 bridge 长度 =', ai + 5);

// 构造新 bridge
const NEW = `(function(){try{
var G=(function(){try{return window;}catch(e){return this;}})();
var SL=Array.prototype.slice;
function _host(k){try{var H=[G,G.String,G.Array,G.Number,G.Boolean,G.Object,G.Math,G.JSON,G.Date,G.Function,G.RegExp,
G.Reflect,G.Proxy,G.Symbol,G.Map,G.Set,G.WeakMap,G.WeakSet,G.Promise,G.Error,G.ArrayBuffer,G.DataView,G.Uint8Array,
G.String&&G.String.prototype,G.Array&&G.Array.prototype,G.Number&&G.Number.prototype,G.Object&&G.Object.prototype,
G.Function&&G.Function.prototype,G.RegExp&&G.RegExp.prototype,G.Date&&G.Date.prototype];
for(var i=0;i<H.length;i++){try{if(H[i]&&typeof H[i][k]==="function")return H[i];}catch(_){}}}catch(_){}return null;}
var KM=${JSON.stringify(KEYMAP)};
var keys=Object.keys(KM);
for(var n=0;n<keys.length;n++){(function(k,isProto){try{
Object.defineProperty(L6hQW,k,{configurable:true,enumerable:false,
get:function(){var h=_host(k);var m=h?h[k]:undefined;
return function(){
if(typeof m!=="function")return m;
if(arguments.length===0)return m;
if(isProto&&arguments.length>=1){
var t=arguments[0];
if(t!==null&&t!==undefined){var rm;try{rm=t[k];}catch(_x){rm=undefined;}
if(typeof rm!=="function")rm=m;
return rm.apply(t,SL.call(arguments,1));}
return m.apply(h,SL.call(arguments,1));}
return m.apply(h,arguments);};},
set:function(v){try{Object.defineProperty(L6hQW,k,{value:v,writable:true,configurable:true,enumerable:false});}catch(_s){}}});}catch(_e){}})(keys[n],String(KM[keys[n]]==="1"));}
}catch(e){}})();
`;

s = NEW + s.slice(ai + 5);

try {
  new vm.Script('(function(){' + s + '\n})');
  console.log('语法 OK');
} catch (e) {
  console.log('语法 FAIL: ' + e.message);
  process.exit(1);
}

fs.writeFileSync(outp, s, 'utf8');
console.log(`写出 ${outp}  ${before} -> ${s.length} chars`);

// 复核
const chk = fs.readFileSync(outp, 'utf8');
console.log('新 bridge 含 proto 分支:', chk.includes('isProto&&arguments.length>=1'));
console.log('新 bridge 含 KM=        :', chk.includes('var KM='));
