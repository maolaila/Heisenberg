"""Minimal runtime shell for one unit."""


class Runtime:
    def __init__(self, clock):
        self.clock = clock
        self.calls = []
        self.main_loop_hits = []

    def call(self, name, *args):
        self.calls.append((name, args))

    def tick(self):
        raise NotImplementedError

    def emit(self, code, msg):
        raise NotImplementedError
