const origDP = Object.defineProperty;          // capture before patching (Q4)
const libOwned = new Map();                     // keys the library has claimed

function install(k) {
  if (Object.prototype.hasOwnProperty.call(T, k)) return;
  origDP(T, k, {
    configurable: true, enumerable: false,      // the library's defineProperty still works
    get() {
      if (libOwned.has(k)) return libOwned.get(k);  // the library's value wins from now on
      const r = lookup(k);
      if (!r) return undefined;                 // don't fake a key you can't serve
      const { h, v } = r;
      if (typeof v !== 'function') return () => v;
      return r.proto
        ? (...a) => (a.length ? v.apply(a[0], a.slice(1)) : v)
        : (...a) => v.apply(h, a);
    },
    set(v) { libOwned.set(k, v); },             // catches `T[k] = v`
  });
}

// Q4: watch defineProperty calls on T. If one replaces your accessor, that's fine; it's just logged.
const note = (o, k, d) => { if (o === T) console.debug('lib defines', k, d); };
Object.defineProperty = function (o, k, d) { note(o, k, d); return origDP(o, k, d); };
const origRDP = Reflect.defineProperty;
Reflect.defineProperty = (o, k, d) => (note(o, k, d), origRDP(o, k, d));
const origDPs = Object.defineProperties;
Object.defineProperties = (o, ps) => { for (const k of Reflect.ownKeys(ps)) note(o, k, ps[k]); return origDPs(o, ps); };

for (const k of KEYS) install(k);