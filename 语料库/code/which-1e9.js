// (1) A: 1e9 IS a loop bound (b=a=1e9; loop runs while i<b, calling register(A,delay) each pass)
//     before: case 0:a=1e9;b=a;pc=3;break;
case 0:pc=1;break;   // go straight to the exit state

// (2) B: 1e9 IS a loop bound (same pattern: b=a=1e9; loop runs while i<b, calling register(B,delay2))
//     before: case 8:a=1e9;b=a;pc=0;break;
case 8:pc=7;break;   // go straight to the exit state

// (3) t.limit: NOT a loop bound. It's a plain property value in an object
//     literal, so nothing iterates over it and it can't cause a spin. Leave it as is.

// Caveat: (1) and (2) skip every register(...) call. That only keeps external
// behaviour the same if register is a no-op or idempotent. If it has to run at
// least once, keep one call:
//   case 0:register(A,delay);pc=1;break;
//   case 8:register(B,delay2);pc=7;break;