#!/usr/bin/env python3
"""A small VST3 host over ctypes, for the checks Steinberg's validator doesn't make.

    host.py build/Drive.vst3            describe it, play it, save and load it, time it
    host.py build/Drive.vst3 --block-size-matters
                                        don't expect the same sound in blocks of another size
    host.py build/Drive.vst3 --traps    also expect it to trap, and to be survived
    host.py build/Drive.vst3 --window shot.png
                                        open its editor off screen, drag the first knob, take a picture
    host.py build/Drive.vst3 --both     the graphics card has to draw its window, and as the processor does
    host.py build/Gain.vst3 --type 280 215 "-6 dB"
                                        click on a value there, and type another
"""
import faulthandler, _ctypes, ctypes as C, math, os, struct, sys, threading, time, zlib

P, I, U, D, F = C.c_uint64, C.c_int32, C.c_uint32, C.c_double, C.c_float

def iid(a, b, c, d):
    """An interface's id. Windows keeps the first half in COM's order."""
    x = b"".join(x.to_bytes(4, "big") for x in (a, b, c, d))
    return x[3::-1] + x[5:3:-1] + x[7:5:-1] + x[8:] if sys.platform == "win32" else x
COMPONENT = iid(0xE831FF31, 0xF2D54301, 0x928EBBEE, 0x25697802)
PROCESSOR = iid(0x42043F99, 0xB7DA453C, 0xA569E79D, 0x9AAEC33D)
CONTROLLER = iid(0xDCD7BBE3, 0x7742448D, 0xA874AACC, 0x979C759E)
TIMER = iid(0x10BDD94F, 0x41424774, 0x821FAD8F, 0xECA72CA9)
CONTENT_SCALE = iid(0x65ED9690, 0x8AC44525, 0x8AADEF7A, 0x72EA703F)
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
        inside = {"darwin": f"MacOS/{name}", "win32": f"x86_64-win/{name}.vst3"}.get(sys.platform, f"x86_64-linux/{name}.so")
        self.lib = C.CDLL(os.path.abspath(f"{bundle}/Contents/{inside}"))
        opened = {"darwin": ["bundleEntry"], "win32": []}.get(sys.platform, ["ModuleEntry"])
        for f in opened: getattr(self.lib, f).argtypes = [P]; getattr(self.lib, f).restype = C.c_bool; assert getattr(self.lib, f)(0)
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
    def arrange(self, ins):
        """Asks for this many channels in each input, and for stereo out."""
        a, b = (P * 2)(*[{1: 0x80000, 2: 3}[n] for n in ins]), (P * 1)(3)
        return call(self.p, 3, I, (P, C.addressof(a)), (I, len(ins)), (P, C.addressof(b)), (I, 1)) == 0
    def latency(self): return call(self.p, 6, U)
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

class XWindow:
    """A window on an X server, off screen, so nobody sees it."""
    KIND = b"X11EmbedWindowID"
    def __init__(self, w, h):
        self.w, self.h = w, h
        x = self.x = C.CDLL("libX11.so.6")
        for f in "XOpenDisplay", "XDefaultRootWindow", "XCreateWindow", "XGetImage": getattr(x, f).restype = C.c_void_p
        self.d = C.c_void_p(x.XOpenDisplay(None)); assert self.d, "no X server"
        x.XSetErrorHandler(None)
        attrs = (C.c_ulong * 14)(); C.cast(attrs, C.POINTER(I))[22] = 1          # override_redirect
        self.win = C.c_void_p(x.XCreateWindow(self.d, C.c_void_p(x.XDefaultRootWindow(self.d)), -4000, -4000, w, h, 0, 0, 0, None, C.c_ulong(1 << 9), attrs))
        self.comp = C.CDLL("libXcomposite.so.1"); self.comp.XCompositeRedirectWindow(self.d, self.win, 0)
        x.XMapWindow(self.d, self.win); x.XSync(self.d, 0)
        self.handle = self.win.value
    def find(self):
        a, b, kids, n = C.c_void_p(), C.c_void_p(), C.POINTER(C.c_ulong)(), U()
        self.x.XQueryTree(self.d, self.win, C.byref(a), C.byref(b), C.byref(kids), C.byref(n)); self.child = kids[0]
    def pump(self): self.x.XSync(self.d, 0)
    def mouse(self, what, x, y):
        kind = {"down": 4, "up": 5, "move": 6}[what]
        e = (C.c_long * 24)(); C.cast(e, C.POINTER(I))[0] = kind; e[3], e[4] = self.d.value, self.child
        ints = C.cast(e, C.POINTER(I)); ints[16], ints[17], ints[21] = x, y, 0 if what == "move" else 1
        self.x.XSendEvent(self.d, C.c_ulong(self.child), 0, C.c_long(0), e); self.x.XSync(self.d, 0)
    def key(self, letter):
        self.x.XKeysymToKeycode.argtypes = [C.c_void_p, C.c_ulong]
        e = (C.c_long * 24)(); C.cast(e, C.POINTER(I))[0] = 2; e[3], e[4] = self.d.value, self.child
        ints = C.cast(e, C.POINTER(I)); ints[21] = self.x.XKeysymToKeycode(self.d, 0xFF0D if letter == "\r" else ord(letter))
        self.x.XSendEvent(self.d, C.c_ulong(self.child), 0, C.c_long(0), e); self.x.XSync(self.d, 0)
    def pixels(self):
        self.x.XSync(self.d, 0)
        self.comp.XCompositeNameWindowPixmap.restype = C.c_ulong
        pix = self.comp.XCompositeNameWindowPixmap(self.d, self.win); self.x.XSync(self.d, 0)
        img = self.x.XGetImage(self.d, C.c_ulong(pix), 0, 0, self.w, self.h, C.c_ulong(0xFFFFFFFF), 2)
        return self.w, self.h, C.string_at(C.cast(img + 16, C.POINTER(P))[0], self.w * self.h * 4)
    def resize(self, w, h): self.w, self.h = w, h; self.x.XResizeWindow(self.d, self.win, w, h); self.pump()
    def close(self): self.x.XDestroyWindow(self.d, self.win); self.x.XCloseDisplay(self.d)

class WinWindow:
    """A window on Windows, behind the others. It has to be on the screen, as nothing is drawn elsewhere."""
    KIND = b"HWND"
    def __init__(self, w, h):
        self.w, self.h = w, h
        u = self.u = C.WinDLL("user32"); g = self.g = C.WinDLL("gdi32")
        for lib, names in (u, "CreateWindowExW GetWindow GetDC SendMessageW"), (g, "CreateCompatibleDC CreateCompatibleBitmap SelectObject"):
            for n in names.split(): getattr(lib, n).restype = P
        u.SetProcessDpiAwarenessContext(C.c_int64(-4))
        # A popup that never takes the focus or a place in the task bar.
        self.handle = u.CreateWindowExW(0x08000080, "STATIC", "host", 0x80000000 | 0x02000000, 0, 0, w, h, P(0), P(0), P(0), P(0))
        assert self.handle, f"no window: error {C.GetLastError()}"
        u.SetWindowPos(P(self.handle), P(1), 0, 0, 0, 0, 1 | 2 | 16 | 64)          # last, shown, and without the focus
    def find(self): self.child = self.u.GetWindow(P(self.handle), 5); assert self.child, "there is no window in the host's"
    def pump(self):
        m = (C.c_byte * 48)()
        while self.u.PeekMessageW(m, P(0), 0, 0, 1): self.u.TranslateMessage(m); self.u.DispatchMessageW(m)
    def mouse(self, what, x, y):
        self.u.SendMessageW(P(self.child), {"down": 0x201, "up": 0x202, "move": 0x200}[what], P(0 if what == "up" else 1), C.c_int64((y & 0xFFFF) << 16 | (x & 0xFFFF)))
    def key(self, letter):
        # To whoever has the keyboard, as the system would.
        self.u.GetFocus.restype = P; self.u.SendMessageW(P(self.u.GetFocus()), 0x102, P(ord(letter)), C.c_int64(1))
    def pixels(self):
        self.pump()
        w, h, g, u = self.w, self.h, self.g, self.u
        screen = u.GetDC(P(0)); dc = g.CreateCompatibleDC(P(screen)); bitmap = g.CreateCompatibleBitmap(P(screen), w, h); old = g.SelectObject(P(dc), P(bitmap))
        assert u.PrintWindow(P(self.handle), P(dc), 2), "the window can't be photographed"
        g.SelectObject(P(dc), P(old))
        info = struct.pack("<IiiHHIIiiIII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0, 0); out = C.create_string_buffer(w * h * 4)
        assert g.GetDIBits(P(dc), P(bitmap), 0, h, out, info, 0) == h
        g.DeleteObject(P(bitmap)); g.DeleteDC(P(dc)); u.ReleaseDC(P(0), P(screen))
        return w, h, out.raw
    def resize(self, w, h): self.w, self.h = w, h; self.u.SetWindowPos(P(self.handle), P(0), 0, 0, w, h, 2 | 4 | 16); self.pump()
    def close(self): self.u.DestroyWindow(P(self.handle)); self.pump()

class Point(C.Structure): _fields_ = [("x", D), ("y", D)]
class Rect(C.Structure): _fields_ = [("x", D), ("y", D), ("w", D), ("h", D)]
class MacWindow:
    """A window on a Mac, at a corner and behind the others."""
    KIND = b"NSView"
    def __init__(self, w, h):
        self.w, self.h = w, h
        from ctypes import util
        self.o = C.CDLL(util.find_library("objc")); C.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
        self.cg = C.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"); self.cf = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.o.objc_getClass.restype = self.o.sel_registerName.restype = P
        self.app = self.send(self.cls("NSApplication"), "sharedApplication")
        self.send(self.app, "setActivationPolicy:", None, (C.c_int64, 1))      # no icon in the dock
        self.win = self.send(self.send(self.cls("NSWindow"), "alloc"), "initWithContentRect:styleMask:backing:defer:", P, (Rect, Rect(0, 0, w, h)), (P, 0), (P, 2), (C.c_bool, False))
        self.send(self.win, "setReleasedWhenClosed:", None, (C.c_bool, False))
        self.handle = self.send(self.win, "contentView")
        self.send(self.win, "orderBack:", None, (P, 0))
    def cls(self, name): return self.o.objc_getClass(name.encode())
    def send(self, to, what, ret=P, *args):
        return C.CFUNCTYPE(ret, P, P, *[t for t, _ in args])(C.cast(self.o.objc_msgSend, C.c_void_p).value)(to, self.o.sel_registerName(what.encode()), *[v for _, v in args])
    def find(self):
        kids = self.send(self.handle, "subviews"); assert self.send(kids, "count") == 1, "there is no view in the host's"
        self.child = self.send(kids, "objectAtIndex:", P, (P, 0))
    def pump(self): self.cf.CFRunLoopRunInMode.argtypes = [P, D, C.c_bool]; self.cf.CFRunLoopRunInMode(P.in_dll(self.cf, "kCFRunLoopDefaultMode").value, 0.0, False)
    def mouse(self, what, x, y):
        kind = {"down": 1, "up": 2, "move": 6}[what]
        e = self.send(self.cls("NSEvent"), "mouseEventWithType:location:modifierFlags:timestamp:windowNumber:context:eventNumber:clickCount:pressure:", P,
                      (P, kind), (Point, Point(x, self.h - y)), (P, 0), (D, time.monotonic()), (P, self.send(self.win, "windowNumber")), (P, 0), (P, 0), (P, 1), (F, 1.0))
        self.send(self.win, "sendEvent:", None, (P, e))
    def key(self, letter):
        text = self.send(self.cls("NSString"), "stringWithUTF8String:", P, (C.c_char_p, letter.encode()))
        e = self.send(self.cls("NSEvent"), "keyEventWithType:location:modifierFlags:timestamp:windowNumber:context:characters:charactersIgnoringModifiers:isARepeat:keyCode:", P,
                      (P, 10), (Point, Point(0, 0)), (P, 0), (D, time.monotonic()), (P, self.send(self.win, "windowNumber")), (P, 0), (P, text), (P, text), (C.c_bool, False), (C.c_uint16, 0))
        self.send(self.win, "sendEvent:", None, (P, e))
    def pixels(self):
        # What the screen shows of this window. Only the user can let a program see the others.
        self.send(self.cls("CATransaction"), "flush", None); time.sleep(0.1); self.pump()
        shot = self.cg.CGWindowListCreateImage; shot.restype = P; shot.argtypes = [Rect, U, U, U]
        image = shot(Rect(math.inf, math.inf, 0, 0), 8, self.send(self.win, "windowNumber", U), 1 | 8)
        assert image, "the window can't be photographed"
        for f in "CGImageGetWidth", "CGImageGetHeight", "CGColorSpaceCreateDeviceRGB", "CGBitmapContextCreate": getattr(self.cg, f).restype = P
        w, h = self.cg.CGImageGetWidth(P(image)), self.cg.CGImageGetHeight(P(image)); out = C.create_string_buffer(w * h * 4)
        context = self.cg.CGBitmapContextCreate(out, P(w), P(h), P(8), P(w * 4), P(self.cg.CGColorSpaceCreateDeviceRGB()), U(0x2002))
        self.cg.CGContextDrawImage.argtypes = [P, Rect, P]; self.cg.CGContextDrawImage(context, Rect(0, 0, w, h), image)
        return w, h, out.raw
    def resize(self, w, h): self.w, self.h = w, h; self.send(self.win, "setContentSize:", None, (Point, Point(w, h))); self.pump()
    def close(self): self.send(self.win, "close", None); self.pump()

class Editor:
    """The plugin's editor, in a window that isn't in anybody's way."""
    def __init__(self, plugin):
        self.p, self.log, self.timers, self.unsaved = plugin, [], [], 0
        plugin.editors = getattr(plugin, "editors", []) + [self]       # it keeps our handler until it's gone itself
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
        def make_room(_, view, rect): r = C.cast(rect, C.POINTER(I)); self.resize(r[2] - r[0], r[3] - r[1]); return 0
        self.frame = HostObject(t(I, P, P, P)(make_room)); q = t(I, P, P, P)(query)
        self.frame.fns.append(q); self.frame.table[0] = C.cast(q, C.c_void_p).value
        self.view = call(plugin.k, 17, P, (C.c_char_p, b"editor"))
        assert self.view, "this plugin has no editor"
        self.w, self.h = self.size()
        self.host = (MacWindow if sys.platform == "darwin" else WinWindow if sys.platform == "win32" else XWindow)(self.w, self.h)
        assert call(self.view, 12, I, (P, self.frame.ptr)) == 0
        assert call(self.view, 3, I, (C.c_char_p, self.host.KIND)) == 0 and call(self.view, 3, I, (C.c_char_p, b"nonsense")) != 0
        assert call(self.view, 4, I, (P, self.host.handle), (C.c_char_p, self.host.KIND)) == 0, "the editor didn't open"
        # Only Linux hosts run the timer. Asking for a beat works everywhere, and doesn't wait for one.
        if sys.platform.startswith("linux"): assert self.timers, "the editor asked for no timer"
        out, ident = P(), C.create_string_buffer(TIMER, 16)
        assert call(self.view, 0, I, (P, C.addressof(ident)), (P, C.addressof(out))) == 0; self.ticker = out.value
        call(self.view, 2, U)
        self.beat(); self.host.find()
    def size(self): r = (I * 4)(); assert call(self.view, 9, I, (P, C.addressof(r))) == 0; return r[2] - r[0], r[3] - r[1]
    def resize(self, w, h):
        self.w, self.h = w, h; self.host.resize(w, h)
        size = (I * 4)(0, 0, w, h)
        assert call(self.view, 10, I, (P, C.addressof(size))) == 0, "the editor should follow the host's window"
    def zoom(self, scale):
        """What a host says on a screen with small pixels. Returns whether the window follows."""
        out, ident = P(), C.create_string_buffer(CONTENT_SCALE, 16)
        assert call(self.view, 0, I, (P, C.addressof(ident)), (P, C.addressof(out))) == 0
        answer = call(out.value, 3, I, (F, scale)); call(out.value, 2, U); return answer == 0
    def beat(self, times=1):
        for _ in range(times): self.host.pump(); call(self.ticker, 3, None)
    def ticks_alone(self):
        """Whether a click arrives with nobody asking for a beat."""
        if sys.platform.startswith("linux"): return True
        end = time.monotonic() + 2
        while time.monotonic() < end and not self.log: self.host.pump(); time.sleep(0.005)
        return bool(self.log)
    def drag(self, x0, y0, x1, y1, steps=5):
        self.host.mouse("down", x0, y0); self.beat()
        for i in range(1, steps + 1): self.host.mouse("move", x0 + (x1 - x0) * i // steps, y0 + (y1 - y0) * i // steps); self.beat()
        self.host.mouse("up", x1, y1); self.beat(2); end = time.monotonic() + 2
        # A window that is busy drawing may hear of the end a little later.
        while self.log and self.log[-1][0] != "end" and time.monotonic() < end: self.beat()
    def click(self, x, y): self.host.mouse("down", x, y); self.beat(); self.host.mouse("up", x, y); self.beat(2)
    def write(self, text):
        for letter in text + "\r": self.host.key(letter); self.beat()
    def picture(self, path):
        self.beat(2); w, h, data = self.host.pixels()
        rgb = bytearray(w * h * 3); rgb[0::3], rgb[1::3], rgb[2::3] = data[2::4], data[1::4], data[0::4]
        rows = b"".join(b"\0" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
        chunk = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
        return len(set(zip(data[0::4], data[1::4], data[2::4])))
    def cost(self, beats=120):
        t = time.perf_counter()
        for _ in range(beats): call(self.ticker, 3, None)
        return (time.perf_counter() - t) / beats
    def close(self):
        assert call(self.view, 5, I) == 0 and not self.timers, "the timer should be gone"
        for _ in range(5): self.host.pump(); time.sleep(0.02)
        assert call(self.view, 2, U) == 0, "the view should be freed"
        self.host.close()

def places(e, step=24):
    """Where to try something in a window: all over it, but far apart at first, as most controls are larger than a step."""
    level = lambda at: next(k for k in (4, 2, 1) if all((v - 20) // step % k == 0 for v in at))
    return sorted([(x, y) for y in range(20, e.h, step) for x in range(20, e.w, step)], key=level, reverse=True)

def outlive(p):
    """A thread that used the plugin may end after the host has let go of its file."""
    used, gone = threading.Event(), threading.Event()
    about = C.create_string_buffer(440)
    def work(): call(p.factory, 7, I, (I, 0), (P, C.addressof(about))); used.set(); gone.wait()
    t = threading.Thread(target=work, daemon=True); t.start(); used.wait()
    print("  unloads, and then a thread that used it ends", end="", flush=True)      # a crash comes right after this
    (_ctypes.FreeLibrary if os.name == "nt" else _ctypes.dlclose)(p.lib._handle)
    gone.set(); t.join(); print(": fine")

def layouts(p, tone, ev):
    """A mono track into a stereo effect sounds like a stereo track with the same on both sides."""
    if p.instrument: return
    def play(chs):
        p.stop(); beside = [2] * (p.audio_in - 1)
        assert p.arrange([chs] + beside), f"{chs} in and 2 out should be fine"
        p.start(); return [p.run([tone] * chs, events=ev) for _ in range(8)]
    mono, stereo = play(1), play(2)
    assert mono == stereo, "mono in should sound like the same on both sides"
    assert any(v for block in mono for v in block[1]) or not any(v for block in mono for v in block[0]), "both sides should sound"
    print("  mono in, stereo out: the same as stereo")

def long_blocks(p, tone, size_matters):
    """Hosts promise how long a block can get. When one breaks its word, nothing in the block may get lost."""
    ev = [note(True, 60, 0.8, 0), note(False, 60, 0.8, 400)] if p.takes_notes else []
    def play(most, knob):
        p.stop(); p.start(frames=most)
        out = [p.run([tone, tone], {knob.id: [(300, 0.3)]} if knob else {}, ev)] + [p.run([tone, tone]) for _ in range(20)]
        if knob: call(p.k, 15, I, (U, knob.id), (D, knob.start))
        return [v for block in out for c in block for v in c]
    # A knob that remakes a sound in the background doesn't sound the same twice, so that needs another one.
    for knob in [x for x in p.params if not x.flags & 0x10018 and x.steps == 0][:4] + [None]:
        right = play(512, knob)
        if right == play(512, knob): break
    # Parameters move on every 16th frame, so that is where to cut.
    cut = play(256, knob)
    worst = max(abs(a - b) for a, b in zip(right, cut))
    assert all(map(math.isfinite, cut)) and (size_matters or worst < 0.005), f"a block longer than promised should sound the same, and is off by {worst:.4f}"
    p.stop(); p.start(); print(f"  a block longer than promised: off by {worst:.6f}")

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
    layouts(p, tone, ev); long_blocks(p, tone, "--block-size-matters" in sys.argv)
    knob = p.params[0].id; call(p.k, 15, I, (U, knob), (D, 0.25)); data = p.save()
    call(p.k, 15, I, (U, knob), (D, 0.75)); assert p.load(data) == 0
    assert abs(call(p.k, 14, D, (U, knob)) - 0.25) < 1e-5 or p.params[0].steps, "the session should come back"
    assert p.load(b"nonsense that isn't a session") != 0
    print(f"  session: {len(data)} bytes, comes back; nonsense is refused")
    if "--traps" not in sys.argv: print(f"  cost: {p.cost(notes=(48, 52, 55, 60) if p.takes_notes else ()) * 100:.3f} % of one core")
    if "--window" in sys.argv:
        e = Editor(p); before, at_first = call(p.k, 14, D, (U, knob)), p.save()
        # Somewhere there is a knob. Some need a long drag to reach their next step.
        spot, moves = None, []
        for reach in 30, 150:
            for x, y in places(e):
                e.log.clear(); e.drag(x, y, x, y - reach); moves = [l for l in e.log if l[0] == "set"]
                if e.log: assert e.log[0][0] == "begin" and e.log[-1][0] == "end", f"the host should hear where a move begins and ends, and heard {e.log[:4]} for a drag at {x}, {y}"
                if moves: spot = (x, y); break
            if spot: break
        what = f"a drag at {spot} moved a parameter {len(moves)} times" if spot else "no drag moved a parameter"
        print(f"  editor: {e.w} x {e.h}, {what}; idle beat {e.cost() * 1e6:.0f} us")
        if e.unsaved:
            data, other = p.save(), Plugin(sys.argv[1]); assert other.load(data) == 0 and other.save() == data, "what the window changed should come back"
            other.close(); print(f"  the window changed more than parameters: the host was told, and a session of {len(data)} bytes brings it back")
        # A press that does something every time, from the settings it began with. Pressing a button that is
        # already chosen doesn't, nor does an item of a menu that has closed.
        def answers(x, y):
            assert p.load(at_first) == 0; e.beat(2); e.log.clear()
            e.host.mouse("down", x, y); e.beat(2); heard = bool(e.log); e.host.mouse("up", x, y); e.beat(2)
            return heard
        spot = next(((x, y) for x, y in places(e) if answers(x, y) and answers(x, y)), None)
        if spot:
            assert p.load(at_first) == 0; e.beat(2); e.log.clear(); e.host.mouse("down", *spot)
            assert e.ticks_alone(), "the editor's own timer doesn't run"
            e.host.mouse("up", *spot); e.beat(2)
        else: print("  no press did anything, so whether the editor's own timer runs is unknown")
        # Windows sometimes hasn't put a window together yet when it's photographed, and then it's blank.
        for _ in range(30):
            if (colors := e.picture(sys.argv[sys.argv.index("--window") + 1])) > 2: break
            e.beat(2); time.sleep(0.1)
        assert colors > 2, f"the window shows {colors} colors"
        w, h = e.w, e.h
        if sys.platform != "darwin" and e.zoom(1.5): assert abs(e.w - w * 1.5) <= 1 and abs(e.h - h * 1.5) <= 1 and e.size() == (e.w, e.h), "it should grow with the screen's scale"; e.beat(2); e.zoom(1.0); e.beat(2)
        e.close()
    if "--both" in sys.argv:
        ms = lambda since: (time.perf_counter() - since) * 1000
        def shown(how):
            os.environ["BLOOD_GPU"] = how; t = time.perf_counter(); e = Editor(p); opened, took = ms(t), []
            for _ in range(30): t = time.perf_counter(); e.beat(); took.append(ms(t)); time.sleep(0.02)
            print(f"  {'the processor' if how == 'off' else 'the graphics card'}: opens in {opened:.0f} ms, a frame takes {sorted(took)[15]:.2f} ms, the slowest {max(took):.1f} ms", flush=True)
            one = bytes(e.host.pixels()[2]); e.beat(3); two = bytes(e.host.pixels()[2]); e.close(); return one, one == two
        (card, rests), (hand, _) = shown("say"), shown("off"); del os.environ["BLOOD_GPU"]
        assert len(set(zip(card[0::4], card[1::4], card[2::4]))) > 2, "the graphics card's window is blank"
        # A round corner may be a shade off. The fourth byte is nobody's.
        off = [max(abs(card[i + k] - hand[i + k]) for k in range(3)) for i in range(0, len(card), 4)]
        far = sum(1 for x in off if x > 12)
        if rests: print(f"  both look the same: {max(off)} of 255 apart at most, {far} pixels by more than 12"); assert far <= len(off) // 500, "both should look the same"
        else: print("  it moves by itself, so the two can't be compared")
    if "--type" in sys.argv:
        x, y, text = sys.argv[sys.argv.index("--type") + 1:][:3]; e = Editor(p); e.log.clear()
        e.host.key("1"); e.beat(); assert not e.log, "a key nobody asked for should do nothing"
        e.click(int(x), int(y)); e.log.clear(); e.write(text); moves = [l for l in e.log if l[0] == "set"]
        assert moves, f"typing {text} at {x}, {y} changed nothing"
        print(f"  typed {text}: {p.show(moves[-1][1], moves[-1][2])}"); e.close()
    p.stop(); assert p.close() == 0; print("  freed")
    outlive(p)

if __name__ == "__main__":
    # Whatever hangs says where.
    faulthandler.dump_traceback_later(200, exit=True)
    try: main()
    except AssertionError as e:
        if not str(e): raise
        sys.exit(f"  FAILED: {e}")
