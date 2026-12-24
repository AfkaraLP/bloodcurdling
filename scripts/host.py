#!/usr/bin/env python3
"""A small VST3 host over ctypes, for the checks Steinberg's validator doesn't make.

    host.py build/Drive.vst3            describe it, play it, save and load it, time it
    host.py build/Drive.vst3 --traps    also expect it to trap, and to be survived
    host.py build/Drive.vst3 --window shot.png
                                        open its editor off screen, drag the first knob, take a picture
"""
import ctypes as C, math, os, struct, sys, time, zlib

P, I, U, D, F = C.c_uint64, C.c_int32, C.c_uint32, C.c_double, C.c_float

def iid(a, b, c, d): return b"".join(x.to_bytes(4, "big") for x in (a, b, c, d))
COMPONENT = iid(0xE831FF31, 0xF2D54301, 0x928EBBEE, 0x25697802)
PROCESSOR = iid(0x42043F99, 0xB7DA453C, 0xA569E79D, 0x9AAEC33D)
CONTROLLER = iid(0xDCD7BBE3, 0x7742448D, 0xA874AACC, 0x979C759E)
HANDLER_2 = iid(0xF040B4B3, 0xA36045EC, 0xABCDC045, 0xB4D5A2CC)

class Setup(C.Structure): _fields_ = [("mode", I), ("size", I), ("frames", I), ("rate", D)]
class Bus(C.Structure): _fields_ = [("channels", I), ("silence", P), ("samples", P)]
class Data(C.Structure):
    _fields_ = [("mode", I), ("size", I), ("frames", I), ("nin", I), ("nout", I), ("ins", P), ("outs", P),
                ("pin", P), ("pout", P), ("ein", P), ("eout", P), ("ctx", P)]
class Event(C.Structure): _fields_ = [("bus", I), ("frame", I), ("beat", D), ("flags", C.c_uint16), ("kind", C.c_uint16), ("a", P), ("b", P), ("c", P)]
class Info(C.Structure):
    _pack_ = 4
    _layout_ = "ms"
    _fields_ = [("id", U), ("title", C.c_uint16 * 128), ("short", C.c_uint16 * 128), ("units", C.c_uint16 * 128),
                ("steps", I), ("start", D), ("unit", I), ("flags", I)]

def call(obj, slot, ret, *args):
    """Calls entry `slot` of a COM object. Arguments are (ctype, value) pairs."""
    fn = C.cast(C.cast(obj, C.POINTER(P))[0], C.POINTER(P))[slot]
    return C.CFUNCTYPE(ret, P, *[t for t, _ in args])(fn)(obj, *[v for _, v in args])

def wide(xs): return "".join(chr(c) for c in xs).split("\0")[0]

class HostObject:
    """An object the plugin calls: a vtable of Python functions."""
    def __init__(self, *fns):
        base = [C.CFUNCTYPE(I, P, P, P)(lambda *a: -1), C.CFUNCTYPE(U, P)(lambda t: 1), C.CFUNCTYPE(U, P)(lambda t: 1)]
        self.fns = base + list(fns)
        self.table = (P * len(self.fns))(*[C.cast(f, C.c_void_p).value for f in self.fns])
        self.cell = (P * 1)(C.addressof(self.table))
        self.ptr = C.addressof(self.cell)

class Stream(HostObject):
    def __init__(self, data=b""):
        self.data, self.at = bytearray(data), 0
        def read(_, p, n, done):
            got = bytes(self.data[self.at:self.at + n]); self.at += len(got); C.memmove(p, got, len(got))
            if done: C.cast(done, C.POINTER(I))[0] = len(got)
            return 0
        def write(_, p, n, done):
            self.data += C.string_at(p, n)
            if done: C.cast(done, C.POINTER(I))[0] = n
            return 0
        t = C.CFUNCTYPE(I, P, P, I, P)
        super().__init__(t(read), t(write))

class Queue(HostObject):
    def __init__(self, id, points):
        def point(_, i, off, val):
            C.cast(off, C.POINTER(I))[0], C.cast(val, C.POINTER(D))[0] = points[i]; return 0
        super().__init__(C.CFUNCTYPE(U, P)(lambda t: id), C.CFUNCTYPE(I, P)(lambda t: len(points)), C.CFUNCTYPE(I, P, I, P, P)(point))

class Changes(HostObject):
    def __init__(self, changes):
        self.queues = [Queue(i, pts) for i, pts in changes.items()]
        super().__init__(C.CFUNCTYPE(I, P)(lambda t: len(self.queues)), C.CFUNCTYPE(P, P, I)(lambda t, i: self.queues[i].ptr))

class Events(HostObject):
    def __init__(self, events=()):
        self.events = list(events)
        def get(_, i, out): C.memmove(out, C.byref(self.events[i]), C.sizeof(Event)); return 0
        def add(_, e): x = Event(); C.memmove(C.byref(x), e, C.sizeof(Event)); self.events.append(x); return 0
        super().__init__(C.CFUNCTYPE(I, P)(lambda t: len(self.events)), C.CFUNCTYPE(I, P, I, P)(get), C.CFUNCTYPE(I, P, P)(add))

def note(on, key, velocity=1.0, frame=0):
    v = int.from_bytes(bytes(F(velocity)), "little")
    return Event(0, frame, 0.0, 0, 0, key << 16, v, 0xFFFFFFFF) if on else Event(0, frame, 0.0, 0, 1, key << 16 | v << 32, 0xFFFFFFFF, 0)

class Plugin:
    def __init__(self, bundle, index=0):
        name = os.path.basename(bundle.rstrip("/"))[:-5]
        self.lib = C.CDLL(f"{bundle}/Contents/x86_64-linux/{name}.so")
        self.lib.GetPluginFactory.restype = P
        self.factory = self.lib.GetPluginFactory()
        self.count = call(self.factory, 4, I)
        k = C.create_string_buffer(440); assert call(self.factory, 7, I, (I, index), (P, C.addressof(k))) == 0
        self.name, self.category = k.raw[52:116].split(b"\0")[0].decode(), k.raw[120:248].split(b"\0")[0].decode()
        out = P(); ident = C.create_string_buffer(COMPONENT, 16)
        assert call(self.factory, 6, I, (P, C.addressof(k)), (P, C.addressof(ident)), (P, C.addressof(out))) == 0
        self.c = out.value; assert call(self.c, 3, I, (P, 0)) == 0
        self.p, self.k = self.query(PROCESSOR), self.query(CONTROLLER)
        self.audio_in, self.instrument = call(self.c, 7, I, (I, 0), (I, 0)), "Instrument" in self.category
        self.takes_notes = call(self.c, 7, I, (I, 1), (I, 0)) > 0
        self.params = []
        for i in range(call(self.k, 8, I)):
            x = Info(); assert call(self.k, 9, I, (I, i), (P, C.addressof(x))) == 0
            self.params.append(x)
    def query(self, what):
        ident, out = C.create_string_buffer(what, 16), P()
        assert call(self.c, 0, I, (P, C.addressof(ident)), (P, C.addressof(out))) == 0
        return out.value
    def id(self, title): return next(x.id for x in self.params if wide(x.title) == title)
    def show(self, id, x):
        s = (C.c_uint16 * 128)(); assert call(self.k, 10, I, (U, id), (D, x), (P, C.addressof(s))) == 0; return wide(s)
    def start(self, rate=48000.0, frames=512):
        s = Setup(0, 0, frames, rate); assert call(self.p, 7, I, (P, C.addressof(s))) == 0
        call(self.c, 11, I, (C.c_uint8, 1)); call(self.p, 8, I, (C.c_uint8, 1))
    def stop(self): call(self.p, 8, I, (C.c_uint8, 0)); call(self.c, 11, I, (C.c_uint8, 0))
    def run(self, xs, params=None, events=(), side=None):
        n = len(xs[0]); keep = []
        def buses(chs):
            bufs = [(F * n)(*c) for c in chs]; ptrs = (P * len(bufs))(*[C.addressof(b) for b in bufs]); keep.extend([bufs, ptrs])
            return bufs, Bus(len(bufs), 0, C.addressof(ptrs))
        ins = [buses(xs)[1]] if not self.instrument else []
        if self.audio_in > len(ins): ins.append(buses(side or [[0.0] * n] * 2)[1])
        ia = (Bus * max(len(ins), 1))(*ins); outs, ob = buses([[0.0] * n] * 2)
        ch, ev, sent = Changes(params or {}), Events(events), Events()
        d = Data(0, 0, n, len(ins), 1, C.addressof(ia), C.addressof(ob), ch.ptr, 0, ev.ptr, sent.ptr, 0)
        assert call(self.p, 9, I, (P, C.addressof(d))) == 0
        self.sent = sent.events
        frames = [e.frame for e in self.sent]
        assert frames == sorted(frames), f"notes should be sent in time order: {frames}"
        return [list(b) for b in outs]
    def save(self): s = Stream(); assert call(self.c, 13, I, (P, s.ptr)) == 0; return bytes(s.data)
    def load(self, data): s = Stream(data); return call(self.c, 12, I, (P, s.ptr))
    def close(self):
        for o in (self.p, self.k): call(o, 2, U)
        call(self.c, 4, I); return call(self.c, 2, U)

    def cost(self, seconds=1.0, frames=512, notes=()):
        """Seconds of processor time per second of sound, calling `process` with nothing changing."""
        n = frames; noise = [math.sin(i * i * 0.1) * 0.5 for i in range(n)]
        bufs = [(F * n)(*noise) for _ in range(4)]; outs = [(F * n)() for _ in range(2)]
        ip, sp, op = (P * 2)(*map(C.addressof, bufs[:2])), (P * 2)(*map(C.addressof, bufs[2:])), (P * 2)(*map(C.addressof, outs))
        both = [Bus(2, 0, C.addressof(ip)), Bus(2, 0, C.addressof(sp))]; use = (both if not self.instrument else both[1:])[:self.audio_in]
        ia, ob = (Bus * 2)(*use), Bus(2, 0, C.addressof(op))
        if notes: self.run([[0.0] * n] * 2, events=[note(True, k) for k in notes])
        d = Data(0, 0, n, len(use), 1, C.addressof(ia), C.addressof(ob), 0, 0, 0, 0, 0)
        fn = C.CFUNCTYPE(I, P, P)(C.cast(C.cast(self.p, C.POINTER(P))[0], C.POINTER(P))[9]); at = C.addressof(d)
        blocks = int(seconds * 48000 / n); best = 1e9
        for _ in range(5):
            t = time.perf_counter()
            for _ in range(blocks): fn(self.p, at)
            best = min(best, time.perf_counter() - t)
        return best / (blocks * n / 48000)

class Editor:
    """The plugin's editor in an X11 window that sits off screen, so nobody sees it."""
    def __init__(self, plugin):
        self.p, self.log, self.timers, self.unsaved = plugin, [], [], 0
        x = self.x = C.CDLL("libX11.so.6")
        for f in "XOpenDisplay", "XDefaultRootWindow", "XCreateSimpleWindow", "XGetImage": getattr(x, f).restype = C.c_void_p
        self.d = C.c_void_p(x.XOpenDisplay(None)); assert self.d, "no X server"
        x.XSetErrorHandler(None)
        t = C.CFUNCTYPE
        self.handler = HostObject(t(I, P, U)(lambda _, i: self.log.append(("begin", i)) or 0),
                                  t(I, P, U, D)(lambda _, i, v: self.log.append(("set", i, v)) or 0),
                                  t(I, P, U)(lambda _, i: self.log.append(("end", i)) or 0), t(I, P, I)(lambda _, f: 0))
        def dirty(_, on): self.unsaved += 1; return 0
        self.handler2 = HostObject(t(I, P, C.c_uint8)(dirty))
        def extra(_, what, out):
            if C.string_at(what, 16) != HANDLER_2: C.cast(out, C.POINTER(P))[0] = 0; return -1
            C.cast(out, C.POINTER(P))[0] = self.handler2.ptr; return 0
        q2 = t(I, P, P, P)(extra); self.handler.fns.append(q2); self.handler.table[0] = C.cast(q2, C.c_void_p).value
        call(plugin.k, 16, I, (P, self.handler.ptr))
        self.loop = HostObject(t(I, P, P, I)(lambda *a: 0), t(I, P, P)(lambda *a: 0),
                               t(I, P, P, P)(lambda _, h, ms: self.timers.append(h) or 0), t(I, P, P)(lambda _, h: self.timers.remove(h) or 0))
        def query(_, what, out): C.cast(out, C.POINTER(P))[0] = self.loop.ptr; return 0
        self.frame = HostObject(t(I, P, P, P)(lambda *a: 0)); q = t(I, P, P, P)(query)
        self.frame.fns.append(q); self.frame.table[0] = C.cast(q, C.c_void_p).value
        self.view = call(plugin.k, 17, P, (C.c_char_p, b"editor"))
        assert self.view, "this plugin has no editor"
        r = (I * 4)(); assert call(self.view, 9, I, (P, C.addressof(r))) == 0
        self.w, self.h = r[2] - r[0], r[3] - r[1]
        attrs = (C.c_ulong * 14)(); C.cast(attrs, C.POINTER(I))[22] = 1          # override_redirect
        root = C.c_void_p(x.XDefaultRootWindow(self.d))
        x.XCreateWindow.restype = C.c_void_p
        self.win = C.c_void_p(x.XCreateWindow(self.d, root, -4000, -4000, self.w, self.h, 0, 0, 0, None, C.c_ulong(1 << 9), attrs))
        comp = self.comp = C.CDLL("libXcomposite.so.1"); comp.XCompositeRedirectWindow(self.d, self.win, 0)
        x.XMapWindow(self.d, self.win); x.XSync(self.d, 0)
        assert call(self.view, 12, I, (P, self.frame.ptr)) == 0
        assert call(self.view, 4, I, (P, self.win.value), (C.c_char_p, b"X11EmbedWindowID")) == 0, "the editor didn't open"
        assert self.timers, "the editor asked for no timer"
        self.beat()
        a, b, kids, n = C.c_void_p(), C.c_void_p(), C.POINTER(C.c_ulong)(), U()
        x.XQueryTree(self.d, self.win, C.byref(a), C.byref(b), C.byref(kids), C.byref(n)); self.child = kids[0]
    def beat(self, times=1):
        for _ in range(times):
            self.x.XSync(self.d, 0)
            for h in list(self.timers): call(h, 3, None)
    def mouse(self, kind, x, y, button=0, state=0):
        """kind: 4 press, 5 release, 6 move."""
        e = (C.c_long * 24)(); C.cast(e, C.POINTER(I))[0] = kind; e[3], e[4] = self.d.value, self.child
        ints = C.cast(e, C.POINTER(I)); ints[16], ints[17], ints[20], ints[21] = x, y, state, button
        self.x.XSendEvent(self.d, C.c_ulong(self.child), 0, C.c_long(0), e); self.x.XSync(self.d, 0)
    def drag(self, x0, y0, x1, y1, steps=5):
        self.mouse(4, x0, y0, 1); self.beat()
        for i in range(1, steps + 1): self.mouse(6, x0 + (x1 - x0) * i // steps, y0 + (y1 - y0) * i // steps); self.beat()
        self.mouse(5, x1, y1, 1); self.beat(2)
    def picture(self, path):
        self.x.XSync(self.d, 0)
        self.comp.XCompositeNameWindowPixmap.restype = C.c_ulong
        pix = self.comp.XCompositeNameWindowPixmap(self.d, self.win); self.x.XSync(self.d, 0)
        img = self.x.XGetImage(self.d, C.c_ulong(pix), 0, 0, self.w, self.h, C.c_ulong(0xFFFFFFFF), 2)
        data = C.string_at(C.cast(img + 16, C.POINTER(P))[0], self.w * self.h * 4)
        rgb = bytearray(self.w * self.h * 3); rgb[0::3], rgb[1::3], rgb[2::3] = data[2::4], data[1::4], data[0::4]
        rows = b"".join(b"\0" + rgb[y * self.w * 3:(y + 1) * self.w * 3] for y in range(self.h))
        chunk = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    def cost(self, beats=120):
        t = time.perf_counter(); self.beat(beats); return (time.perf_counter() - t) / beats
    def close(self):
        assert call(self.view, 5, I) == 0 and not self.timers, "the timer should be gone"
        assert call(self.view, 2, U) == 0, "the view should be freed"
        self.x.XDestroyWindow(self.d, self.win); self.x.XCloseDisplay(self.d)

def main():
    p = Plugin(sys.argv[1])
    print(f"{p.name} ({p.category}), {p.count} plugin(s) in the file")
    for x in p.params:
        if not x.flags & 16: print(f"  {wide(x.title):16} {p.show(x.id, 0.0):>10} .. {p.show(x.id, 1.0):<10} starts at {p.show(x.id, x.start)}")
    p.start()
    n = 512; tone = [math.sin(i * 0.05) * 0.5 for i in range(n)]
    # A low one too: that is where drums are.
    ev = [note(on, k, 0.8, 0 if on else 400) for on in (True, False) for k in (36, 60)] if p.takes_notes else []
    out = p.run([tone, tone], events=ev)
    # Some start late: play on until past the latency.
    for _ in range(call(p.p, 6, U) // n + 4):
        if max(abs(v) for c in out for v in c) < 0.001: out = p.run([tone, tone], events=ev)
    assert all(math.isfinite(v) for c in out for v in c); peak = max(abs(v) for c in out for v in c)
    print(f"  plays: peak {peak:.3f}")
    if peak < 0.0001: print("  SILENT at its starting settings: fine for a gate, a bug for most things")
    if "--traps" in sys.argv:
        assert out == [list(map(lambda v: F(v).value, tone))] * 2, "the dry signal should come through"
        p.stop(); p.start(); print("  survived a trap, passed the input through, and started again")
    knob = p.params[0].id; call(p.k, 15, I, (U, knob), (D, 0.25)); data = p.save()
    call(p.k, 15, I, (U, knob), (D, 0.75)); assert p.load(data) == 0
    assert abs(call(p.k, 14, D, (U, knob)) - 0.25) < 1e-5 or p.params[0].steps, "the session should come back"
    assert p.load(b"nonsense that isn't a session") != 0
    print(f"  session: {len(data)} bytes, comes back; nonsense is refused")
    if "--traps" not in sys.argv: print(f"  cost: {p.cost(notes=(48, 52, 55, 60) if p.takes_notes else ()) * 100:.3f} % of one core")
    if "--window" in sys.argv:
        e = Editor(p); before = call(p.k, 14, D, (U, knob))
        # Somewhere there is a knob. Some need a long drag to reach their next step.
        spot, moves = None, []
        for step, reach in (24, 30), (24, 150):
            for x, y in [(x, y) for y in range(20, e.h, step) for x in range(20, e.w, step)]:
                e.log.clear(); e.drag(x, y, x, y - reach); moves = [l for l in e.log if l[0] == "set"]
                if e.log: assert e.log[0][0] == "begin" and e.log[-1][0] == "end", f"the host should hear where a move begins and ends, and heard {e.log[:4]} for a drag at {x}, {y}"
                if moves: spot = (x, y); break
            if spot: break
        what = f"a drag at {spot} moved a parameter {len(moves)} times" if spot else "no drag moved a parameter"
        print(f"  editor: {e.w} x {e.h}, {what}; idle beat {e.cost() * 1e6:.0f} us")
        if e.unsaved:
            data, other = p.save(), Plugin(sys.argv[1]); assert other.load(data) == 0 and other.save() == data, "what the window changed should come back"
            other.close(); print(f"  the window changed more than parameters: the host was told, and a session of {len(data)} bytes brings it back")
        e.picture(sys.argv[sys.argv.index("--window") + 1]); e.close()
    p.stop(); assert p.close() == 0; print("  freed")

if __name__ == "__main__":
    try: main()
    except AssertionError as e:
        if not str(e): raise
        sys.exit(f"  FAILED: {e}")
