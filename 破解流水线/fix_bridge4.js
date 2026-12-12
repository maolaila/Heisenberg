/**
 * fix_bridge4.js: 落地 claude 的 Proxy 方案（slice wrap-reduce）。
 *
 * 要点（来自 claude）：
 *   - 根因：hostOf 对 reduce 只找到 Array.prototype，
 *     于是 Array.prototype.reduce.apply(Array.prototype,[arr,fn,init]) 崩
 *   - NS.JSON 也坏：JSON 是对象不是函数，hostOf 找不到
 *   - 修法：静态宿主先扫（只接受函数），再扫原型，最后才接受非函数值
 *   - 返回 Proxy：仍可调用，且转发属性访问 / new
 *
 * 用法: node fix_bridge4.js <in> <out>
 */
const fs = require('fs');
const vm = require('vm');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_bridge4.js <in> <out>'); process.exit(2); }

const KEYMAP = JSON.parse(fs.readFileSync('D:\\bxs495b\\tools\\apkeys.json', 'utf8'));
const keys = Object.keys(KEYMAP);
console.log(`apkeys: ${keys.length} keys`);

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

const anchor = '})();\nL6hQW[201298]';
const ai = s.indexOf(anchor);
if (ai < 0) { console.log('找不到 anchor'); process.exit(1); }

const PRE = `(function(){try{
var NS=L6hQW;
var STATIC_HOSTS=[window,String,Array,Number,Boolean,Object,Math,JSON,Date,Function,
RegExp,Reflect,Proxy,Symbol,Map,Set,WeakMap,WeakSet,Promise,Error];
var PROTO_HOSTS=[String.prototype,Array.prototype,Number.prototype,Object.prototype,
Function.prototype,RegExp.prototype,Date.prototype];
function safeGet(h,k){try{return h[k];}catch(_){return undefined;}}
function lookup(k){
  for(var i=0;i<STATIC_HOSTS.length;i++){var v=safeGet(STATIC_HOSTS[i],k);if(typeof v==="function")return{h:STATIC_HOSTS[i],v:v,proto:false};}
  for(var j=0;j<PROTO_HOSTS.length;j++){var v2=safeGet(PROTO_HOSTS[j],k);if(typeof v2==="function")return{h:PROTO_HOSTS[j],v:v2,proto:true};}
  for(var m=0;m<STATIC_HOSTS.length;m++){var v3=safeGet(STATIC_HOSTS[m],k);if(v3!==undefined)return{h:STATIC_HOSTS[m],v:v3,proto:false};}
  return null;
}
function install(k){try{
if(Object.prototype.hasOwnProperty.call(NS,k))return;
Object.defineProperty(NS,k,{configurable:true,enumerable:false,get:function(){
  var r=lookup(k);var v=r?r.v:undefined;
  var call=function(){
    var args=Array.prototype.slice.call(arguments);
    if(!r||typeof v!=="function")return v;
    if(r.proto){
      if(args.length===0)return v;
      var self=args[0];
      return v.apply(self,args.slice(1));
    }
    return v.apply(r.h,args);
  };
  return new Proxy(call,{
    get:function(t,p,rcv){
      if(v!=null&&(typeof v==="object"||typeof v==="function")&&p in v){
        var x=v[p];
        return typeof x==="function"?x.bind(v):x;
      }
      return Reflect.get(t,p,rcv);
    },
    has:function(t,p){
      return (v!=null&&(typeof v==="object"||typeof v==="function")&&p in v)||p in t;
    },
    construct:function(t,args,nt){
      if(typeof v!=="function")throw new TypeError(String(k)+" is not a constructor");
      return Reflect.construct(v,args,nt===t?v:nt);
    }
  });
}});
}catch(_){}}
for(var n=0;n<${keys.length};n++)install(${JSON.stringify(keys)}[n]);
}catch(e){}})();
`;

s = PRE + s.slice(ai + 5);
try { new vm.Script('(function(){' + s + '\n})'); console.log('语法 OK'); }
catch (e) { console.log('语法 FAIL: ' + e.message); process.exit(1); }
fs.writeFileSync(outp, s, 'utf8');
console.log(`写出 ${outp}  ${before} -> ${s.length} chars`);
const c = fs.readFileSync(outp, 'utf8');
console.log('含 Proxy:', c.includes('new Proxy(call'), ' 含 lookup:', c.includes('function lookup'));
