const STATIC_HOSTS = [
  globalThis, String, Array, Number, Boolean, Object, Math, JSON, Date, Function,
  RegExp, Reflect, Proxy, Symbol, Map, Set, WeakMap, WeakSet, Promise, Error,
];
const PROTO_HOSTS = [
  String.prototype, Array.prototype, Number.prototype, Object.prototype,
  Function.prototype, RegExp.prototype, Date.prototype,
];

function safeGet(h, k) { try { return h[k]; } catch (_) { return undefined; } }

// Functions win (static before prototype); then any non-function value (e.g. JSON).
function lookup(k) {
  for (const h of STATIC_HOSTS) { const v = safeGet(h, k); if (typeof v === 'function') return { h, v, proto: false }; }
  for (const h of PROTO_HOSTS)  { const v = safeGet(h, k); if (typeof v === 'function') return { h, v, proto: true  }; }
  for (const h of STATIC_HOSTS) { const v = safeGet(h, k); if (v !== undefined)          return { h, v, proto: false }; }
  return null;
}

function install(NS, k) {
  Object.defineProperty(NS, k, {
    configurable: true,
    enumerable: false,
    get() {
      const r = lookup(k);
      const v = r ? r.v : undefined;

      const call = function (...args) {
        if (!r || typeof v !== 'function') return v;          // plain value
        if (r.proto) {                                         // instance method
          if (args.length === 0) return v;                     // no receiver given
          const [self, ...rest] = args;
          return v.apply(self, rest);                          // NS.reduce(arr, fn, init)
        }
        return v.apply(r.h, args);                             // static: NS.now(), NS.max(1,2)
      };

      // Still a function, but forwards property access / `new` to the real value,
      // so NS.JSON.stringify(x), NS.Array.isArray(a), new NS.Map() all work.
      return new Proxy(call, {
        get(t, p, rcv) {
          if (v != null && (typeof v === 'object' || typeof v === 'function') && p in v) {
            const x = v[p];
            return typeof x === 'function' ? x.bind(v) : x;
          }
          return Reflect.get(t, p, rcv);
        },
        has(t, p) {
          return (v != null && (typeof v === 'object' || typeof v === 'function') && p in v) || p in t;
        },
        construct(t, args, nt) {
          if (typeof v !== 'function') throw new TypeError(`${String(k)} is not a constructor`);
          return Reflect.construct(v, args, nt === t ? v : nt);
        },
      });
    },
  });
}