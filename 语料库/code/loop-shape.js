function f() {
  for (var i = delay; i < 1e9; i++) {
    register(f, delay);   // setInterval(f, 0)
  }
}