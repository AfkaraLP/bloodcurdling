#!/usr/bin/env python3
"""A small CLAP host over ctypes, for the checks clap-validator doesn't make.

    clap.py build/Drive.clap            describe it, play it, save and load it, time it
    clap.py build/Drive.clap --like build/Drive.vst3
                                        expect the same of it as of the VST3 plugin: sound, settings and sessions
    clap.py build/Drive.clap --window shot.png
                                        open its window off screen, drag the first knob, take a picture
"""
import ctypes as C, faulthandler, math, os, sys, time
import host
from host import P, I, U, D, F

B, S, H = C.c_bool, C.c_char_p, C.c_int16
def struct(name, *fields): return type(name, (C.Structure,), {"_fields_": list(fields)})
HEAD = [("size", U), ("time", U), ("space", C.c_uint16), ("type", C.c_uint16), ("flags", U)]
WHOM = [("note_id", I), ("port", H), ("channel", H), ("key", H)]
Note = struct("Note", *HEAD, *WHOM, ("velocity", D))
Expression = struct("Expression", *HEAD, ("kind", I), *WHOM, ("value", D))
Value = struct("Value", *HEAD, ("id", U), ("cookie", P), *WHOM, ("value", D))
Gesture = struct("Gesture", *HEAD, ("id", U))
Midi = struct("Midi", *HEAD, ("port", C.c_uint16), ("data", C.c_uint8 * 3))
Transport = struct("Transport", *HEAD, ("beats", C.c_int64), ("seconds", C.c_int64), ("tempo", D), ("tempo_inc", D), ("ls", C.c_int64), ("le", C.c_int64),
                   ("lss", C.c_int64), ("les", C.c_int64), ("bar_start", C.c_int64), ("bar", I), ("num", C.c_uint16), ("den", C.c_uint16))
KINDS = {0: Note, 1: Note, 2: Note, 3: Note, 4: Expression, 5: Value, 6: Value, 7: Gesture, 8: Gesture, 9: Transport, 10: Midi}
Buffer = struct("Buffer", ("data32", P), ("data64", P), ("channels", U), ("latency", U), ("constant", C.c_uint64))
Process = struct("Process", ("steady", C.c_int64), ("frames", U), ("transport", P), ("ins", P), ("outs", P), ("nin", U), ("nout", U), ("events", P), ("out", P))
Param = struct("Param", ("id", U), ("flags", U), ("cookie", P), ("name", C.c_char * 256), ("module", C.c_char * 1024), ("min", D), ("max", D), ("start", D))
Port = struct("Port", ("id", U), ("name", C.c_char * 256), ("flags", U), ("channels", U), ("type", S), ("in_place", U))
Window = struct("Window", ("api", S), ("handle", P))
About = struct("About", ("version", U * 3), ("id", S), ("name", S), ("vendor", S), ("url", S), ("manual", S), ("support", S), ("v", S), ("text", S), ("features", C.POINTER(S)))
Entry = struct("Entry", ("version", U * 3), ("init", C.CFUNCTYPE(B, S)), ("deinit", C.CFUNCTYPE(None)), ("factory", C.CFUNCTYPE(P, S)))
API = {"darwin": b"cocoa", "win32": b"win32"}.get(sys.platform, b"x11")

def event(cls, kind, at=0, **more): return cls(C.sizeof(cls), at, 0, kind, 0, **more)
ANY = dict(note_id=-1, port=-1, channel=-1, key=-1)
def note(on, key, velocity=0.8, at=0, id=-1, channel=0): return event(Note, 0 if on else 1, at, note_id=id, port=0, channel=channel, key=key, velocity=velocity)
def value(id, x, at=0, mod=False): return event(Value, 6 if mod else 5, at, id=id, **ANY, value=x)

class Table:
    """A C struct of functions, or whatever else goes into 8 bytes each."""
    def __init__(self, *items):
        self.items = items; self.cells = (P * len(items))(*[C.cast(f, C.c_void_p).value if not isinstance(f, int) else f for f in items]); self.ptr = C.addressof(self.cells)
def fn(ret, *args): return lambda f: C.CFUNCTYPE(ret, *args)(f)
def slot(table, n, ret, *args): return C.CFUNCTYPE(ret, *args)(C.cast(table, C.POINTER(P))[n])

class Heard:
    """What a plugin sends, and what is sent to it."""
    def __init__(self, events=()):
        self.events = sorted(events, key=lambda e: e.time)
        self.into = Table(0, fn(U, P)(lambda _: len(self.events)), fn(P, P, U)(lambda _, i: C.addressof(self.events[i])))
        self.sent = []
        def push(_, at):
            kind = C.cast(at, C.POINTER(Gesture))[0].type; e = KINDS[kind](); C.memmove(C.byref(e), at, C.sizeof(e)); assert e.size == C.sizeof(e); self.sent.append(e); return True
        self.out = Table(0, fn(B, P, P)(push))

class Plugin:
    def __init__(self, path, index=0):
        file = f"{path}/Contents/MacOS/{os.path.basename(path)[:-5]}" if sys.platform == "darwin" else path
        self.lib = C.CDLL(os.path.abspath(file)); self.entry = Entry.in_dll(self.lib, "clap_entry")
        assert self.entry.version[0] == 1 and self.entry.init(os.fsencode(path))
        assert not self.entry.factory(b"nonsense"), "there is no such factory"
        f = self.f = self.entry.factory(b"clap.plugin-factory"); self.count = slot(f, 0, U, P)(f)
        self.about = C.cast(slot(f, 1, P, P, U)(f, index), C.POINTER(About))[0]
        self.features = []
        while self.about.features[len(self.features)]: self.features.append(self.about.features[len(self.features)].decode())
        self.log, self.timers, self.asked, self.ask_size = [], [], [], lambda w, h: False
        said = lambda what: fn(None, P)(lambda _: self.asked.append(what))
        def start(_, ms, out): self.timers.append(7); C.cast(out, C.POINTER(U))[0] = 7; return True
        def stop(_, id): self.timers.remove(id); return True
        self.tables = {
            b"clap.params": Table(fn(None, P, U)(lambda _, f: self.asked.append("values")), fn(None, P, U, U)(lambda *a: None), said("flush")),
            b"clap.state": Table(said("dirty")), b"clap.latency": Table(said("latency")), b"clap.tail": Table(said("tail")),
            b"clap.gui": Table(said("hints"), fn(B, P, U, U)(lambda _, w, h: self.ask_size(w, h)), said("show"), said("hide"), fn(None, P, B)(lambda *a: None)),
            b"clap.timer-support": Table(fn(B, P, U, P)(start), fn(B, P, U)(stop)),
            b"clap.preset-load/2": Table(fn(None, P, U, P, P, I, P)(lambda *a: self.asked.append("wrong preset")), fn(None, P, U, P, P)(lambda *a: self.asked.append("preset")))}
        class Host(C.Structure): _fields_ = [("version", U * 3), ("data", P), ("texts", S * 4), ("extension", P), ("restart", P), ("process", P), ("callback", P)]
        self.keep = [fn(P, P, S)(lambda _, id: self.tables[id].ptr if id in self.tables else 0), said("restart"), said("process"), said("callback")]
        self.host = Host((U * 3)(1, 2, 7), 0, (S * 4)(b"clap.py", b"", b"", b"1"), *[C.cast(k, C.c_void_p).value for k in self.keep])
        assert not slot(f, 2, P, P, P, S)(f, C.addressof(self.host), b"nonsense")
        self.p = slot(f, 2, P, P, P, S)(f, C.addressof(self.host), self.about.id); assert self.p and self.do(2, B)
        self.instrument = "instrument" in self.features; self.takes_notes = self.ext("note-ports") and self.of("note-ports", 0, U, (B, True)) > 0
        self.params = [self.info("params", 1, Param, i) for i in range(self.of("params", 0, U))]
        self.ins = [self.info("audio-ports", 1, Port, i, True) for i in range(self.of("audio-ports", 0, U, (B, True)))]
        self.outs = [self.info("audio-ports", 1, Port, i, False) for i in range(self.of("audio-ports", 0, U, (B, False)))]
        self.active = False
    def do(self, n, ret=None, *args): return slot(self.p, n, ret, P, *[t for t, _ in args])(self.p, *[v for _, v in args])
    def ext(self, id): return self.do(10, P, (S, b"clap." + id.encode()))
    def of(self, id, n, ret=None, *args):
        table = self.ext(id); assert table, f"clap.{id} is missing"
        return slot(table, n, ret, P, *[t for t, _ in args])(self.p, *[v for _, v in args])
    def info(self, id, n, cls, i, side=None):
        x = cls(); assert self.of(id, n, B, (U, i), *([] if side is None else [(B, side)]), (P, C.addressof(x))); return x
    def get(self, id): x = D(); assert self.of("params", 2, B, (U, id), (P, C.addressof(x))); return x.value
    def show(self, id, x): s = C.create_string_buffer(128); assert self.of("params", 3, B, (U, id), (D, x), (P, C.addressof(s)), (U, 128)); return s.value.decode()
    def read(self, id, text): x = D(); return x.value if self.of("params", 4, B, (U, id), (S, text.encode()), (P, C.addressof(x))) else None
    def start(self, rate=48000.0, frames=512): assert self.do(4, B, (D, rate), (U, 1), (U, frames)) and self.do(6, B); self.active = True
    def stop(self):
        if self.active: self.do(7); self.do(5); self.active = False
    def run(self, xs, events=(), side=None, transport=None):
        n = len(xs[0]); keep = []
        def port(chs):
            bufs = [(F * n)(*c) for c in chs]; ptrs = (P * len(bufs))(*[C.addressof(b) for b in bufs]); keep.append(ptrs)
            return bufs, Buffer(C.addressof(ptrs), 0, len(bufs), 0, 0)
        ins = [] if self.instrument else [port(xs)]
        if len(self.ins) > len(ins): ins.append(port(side or [[0.0] * n] * 2))
        ia = (Buffer * max(len(ins), 1))(*[b for _, b in ins]); outs, ob = port([[0.0] * n] * 2); heard = Heard(events)
        x = Process(0, n, C.addressof(transport) if transport else 0, C.addressof(ia), C.addressof(ob), len(ins), 1, heard.into.ptr, heard.out.ptr)
        self.status = self.do(9, I, (P, C.addressof(x))); self.sent = heard.sent
        assert self.status in (1, 3); times = [e.time for e in self.sent]
        assert times == sorted(times) and all(t < n for t in times), f"events should be sent in time order: {times}"
        return [list(b) for b in outs]
    def flush(self, events=()): h = Heard(events); self.of("params", 5, None, (P, h.into.ptr), (P, h.out.ptr)); return h.sent
    def set(self, id, x): self.flush([value(id, x)])
    def save(self):
        out = bytearray()
        # A host may take less than it's offered.
        def write(_, p, n): n = min(n, 100); out.extend(C.string_at(p, n)); return n
        s = Table(0, fn(C.c_int64, P, P, C.c_uint64)(write)); assert self.of("state", 0, B, (P, s.ptr)); return bytes(out)
    def load(self, data):
        at = [0]
        def read(_, p, n): got = data[at[0]:at[0] + min(n, 77)]; at[0] += len(got); C.memmove(p, got, len(got)); return len(got)
        s = Table(0, fn(C.c_int64, P, P, C.c_uint64)(read)); return self.of("state", 1, B, (P, s.ptr))
    def close(self): self.stop(); self.do(3)
    def cost(self, quiet=False, notes=(), frames=512):
        """Seconds of processor time per second of sound, calling `process` with nothing changing."""
        n = frames; scale = 1e-39 if quiet else 0.5
        bufs = [(F * n)(*[math.sin(i * i * 0.1) * scale for i in range(n)]) for _ in range(4)]; outs = [(F * n)() for _ in range(2)]
        ptrs = [(P * 2)(*map(C.addressof, b)) for b in (bufs[:2], bufs[2:], outs)]; ports = [Buffer(C.addressof(x), 0, 2, 0, 0) for x in ptrs]
        ia = (Buffer * 2)(*(ports[1:2] * 2 if self.instrument else ports[:2])); ob = ports[2]; none = Heard()
        if notes: self.run([[0.0] * n] * 2, [note(True, k) for k in notes])
        # A list that says 0 costs a call into Python here, and nothing in a real host.
        x = Process(0, n, 0, C.addressof(ia), C.addressof(ob), len(self.ins), 1, 0, 0); f = slot(self.p, 9, I, P, P); at = C.addressof(x); best = 1e9
        for _ in range(5):
            t = time.perf_counter()
            for _ in range(48000 // n): f(self.p, at)
            best = min(best, time.perf_counter() - t)
        return best
    def presets(self):
        """What a host's browser gets to list: a name and a key each."""
        f = self.entry.factory(b"clap.preset-discovery-factory/2")
        if not f: return []
        about = slot(f, 1, P, P, U)(f, 0); id = C.cast(about + 16, C.POINTER(S))[0]; places, found = [], []
        yes = lambda *t: fn(B, *t)(lambda *a: True)
        def place(_, at): places.append(C.cast(at + 16, C.POINTER(U))[0]); return True
        indexer = Table(*[0] * 2, 0, 0, 0, 0, 0, yes(P, P), fn(B, P, P)(place), yes(P, P), fn(P, P, S)(lambda *a: None))
        v = slot(f, 2, P, P, P, S)(f, indexer.ptr, id); assert v and slot(v, 2, B, P)(v) and places == [1]
        nothing = lambda *t: fn(None, *t)(lambda *a: None)
        def begin(_, name, key): found.append([name.decode(), key, None]); return True
        def owner(_, at): kind, id = C.cast(at, C.POINTER(S))[0:2]; assert kind == b"clap"; found[-1][2] = id
        to = Table(0, nothing(P, I, S), fn(B, P, S, S)(begin), fn(None, P, P)(owner), nothing(P, S), nothing(P, U), nothing(P, S), nothing(P, S), nothing(P, C.c_uint64, C.c_uint64), nothing(P, S), nothing(P, S, S))
        assert slot(v, 4, B, P, U, S, P)(v, 1, None, to.ptr); slot(v, 3, None, P)(v)
        return [(n, k) for n, k, id in found if id == self.about.id]
    def load_preset(self, key): return self.of("preset-load/2", 0, B, (U, 1), (S, None), (S, key))

class Pane(host.Editor):
    """The plugin's window, in one that isn't in anybody's way."""
    def __init__(self, plugin):
        self.p, self.log, self.plays = plugin, [], False; made = lambda: plugin.of("gui", 2, B, (S, API), (B, False))
        assert plugin.of("gui", 0, B, (S, API), (B, False)) and not plugin.of("gui", 0, B, (S, b"nonsense"), (B, False)) and not plugin.of("gui", 0, B, (S, API), (B, True))
        assert made(); plugin.of("gui", 3); assert made(), "a window that was made and never shown should make room for another"
        self.w, self.h = self.size()
        self.host = (host.MacWindow if sys.platform == "darwin" else host.WinWindow if sys.platform == "win32" else host.XWindow)(self.w, self.h)
        window = Window(API, self.host.handle); assert plugin.of("gui", 10, B, (P, C.addressof(window))), "the window didn't open"
        assert plugin.of("gui", 13, B)
        if sys.platform.startswith("linux"): assert plugin.timers, "the window asked for no timer"
        self.beat(); self.host.find(); plugin.ask_size = lambda w, h: self.resize(w, h) or True
    def size(self): w, h = U(), U(); assert self.p.of("gui", 5, B, (P, C.addressof(w)), (P, C.addressof(h))); return w.value, h.value
    def resize(self, w, h):
        self.w, self.h = w, h; self.host.resize(w, h); assert self.p.of("gui", 9, B, (U, w), (U, h)), "the window should follow the host's"
    def tick(self):
        if self.p.timers: self.p.of("timer-support", 0, None, (U, self.p.timers[0]))
        else: time.sleep(0.02)
    def beat(self, times=1):
        for _ in range(times):
            self.host.pump(); self.tick(); self.host.pump()
            for e in self.p.flush() if "flush" in self.p.asked and not self.plays else []: self.log.append(("set", e.id, e.value) if e.type == 5 else ({7: "begin", 8: "end"}[e.type], e.id))
            self.p.asked = [a for a in self.p.asked if a != "flush"]
    def drag(self, *at, sure=False):
        """Where a window has its own clock, that may be late, and the end of a drag with it. `sure` if something has to come."""
        super().drag(*at); end = time.monotonic() + 2
        while not self.plays and (self.log[-1][0] != "end" if self.log else sure) and time.monotonic() < end: self.beat()
    def close(self):
        self.p.of("gui", 3); assert not self.p.timers, "the timer should be gone"
        for _ in range(5): self.host.pump(); time.sleep(0.02)
        self.host.close()

def spots(e):
    """Where to try a drag, and how far, until something answers."""
    return [(x, y, reach) for reach in (30, 150) for x, y in host.places(e)]
def known_spots(v):
    """Where the VST3 plugin's window, which is the same one, answers to a drag, and then the first slider or knob, which moves
    either way. That window beats when it's told to, and a CLAP plugin's only by its own clock on macOS and Windows, where
    trying every place takes a minute."""
    e = host.Editor(v); found, until = [], time.monotonic() + 5
    for x, y, reach in spots(e):
        e.log.clear(); e.drag(x, y, x, y - reach); moves = sum(l[0] == "set" for l in e.log)
        if moves and not found or moves > 2: found.append((x, y, reach))
        if moves > 2 or found and time.monotonic() > until: break
    e.close(); return found

def apart(a, b): return max(abs(x - y) for c, d in zip(a, b) for x, y in zip(c, d))

def alike(p, v, tone):
    """The VST3 plugin in the same file is the same plugin."""
    title = lambda x: host.wide(x.title)
    own = [x for x in v.params if not x.flags & 16 and title(x) not in ("Preset",) and not x.flags & 0x8000]
    mine = [x for x in p.params if not x.flags & 16]; steps = {x.id: x.steps or 1 for x in v.params}
    theirs = {x.id: x for x in v.params}
    for x in mine:
        o = theirs[x.id]; assert x.name.decode() == title(o), f"{x.name} is called {title(o)} in VST3"
        for at in (0.0, 0.3, 1.0):
            n = round(at * steps[x.id]) / steps[x.id] if x.flags & 1 else at
            a, b = p.show(x.id, n * x.max), v.show(x.id, n); assert a == b, f"{x.name}: shows {a}, and {b} in VST3"
        # What people can type is what they see, as close as it's written.
        a = p.show(x.id, x.start); b = p.read(x.id, a); assert b is not None and p.show(x.id, b) == a, f"{x.name}: {a} is read as {b}"
    p.stop(); p.start(); v.stop(); v.start(); late, tail = p.of("latency", 0, U), p.of("tail", 0, U); assert late == v.latency(), "both are as late"
    keys = [(0, True, 36), (0, True, 60), (100, True, 67), (400, False, 36), (450, False, 60)] if p.takes_notes else []
    def both(knob):
        p.stop(); v.stop(); p.do(8); p.start(); v.start(); a, b = [], []
        for k in range(12):
            to = [(n, x) for n, x in ((40, 0.3), (300, 0.8))] if knob and k == 2 else []; now = keys if k % 6 == 0 else []
            a += p.run([tone, tone], [value(knob.id, x * knob.max, n) for n, x in to] + [note(on, key, 0.8, at) for at, on, key in now])
            b += v.run([tone, tone], {knob.id: to} if to else {}, [host.note(on, key, 0.8, at) for at, on, key in now])
        if knob: p.set(knob.id, knob.start); host.call(v.k, 15, I, (U, knob.id), (D, knob.start / knob.max))
        return apart(a, b), max(abs(x) for c in a for x in c)
    # A knob that remakes a sound in the background doesn't sound the same twice.
    tried = [both(k) for k in [x for x in mine if not x.flags & 1][:4] + [None]]
    assert min(d for d, _ in tried) < 1e-6 and tried[-1][0] < 1e-6, f"it should sound like the VST3 plugin, and is off by {[f'{d:.6f}' for d, _ in tried]}"
    print(f"  sounds like the VST3 plugin: off by {', '.join(f'{d:.6f}' for d, _ in tried)}, with a peak of {tried[-1][1]:.3f}; {late} frames late, tail {tail}")
    for i, x in enumerate(mine): p.set(x.id, x.min + (x.max - x.min) * ((i * 0.37 + 0.2) % 1.0))
    data = p.save(); assert v.load(data) == 0 and v.save() == data; fresh = [p.get(x.id) for x in mine]
    for x in mine: p.set(x.id, x.start)
    assert p.load(v.save()) and [p.get(x.id) for x in mine] == fresh and "values" in p.asked; print(f"  sessions: {len(data)} bytes, and each format opens the other's")
    for x in mine: p.set(x.id, x.start); host.call(v.k, 15, I, (U, x.id), (D, x.start / x.max))

def modulation(p, tone):
    """Moving a parameter with the host's modulation sounds like setting it, and leaves it where it is."""
    for x in [x for x in p.params if x.flags & 1024 and not x.flags & 1][:6]:
        base, to = x.start, 0.35 if x.start > 0.5 else 0.65
        def play(events):
            p.do(8); ev = [note(True, 60)] if p.takes_notes else []
            out = p.run([tone, tone], events + ev)
            for _ in range(40): out += p.run([tone, tone])
            p.flush([value(x.id, 0.0, mod=True), value(x.id, base)]); return out
        # Not every knob does something here, and some never sound the same twice.
        plain, moved, again = play([]), play([value(x.id, to)]), play([value(x.id, to)])
        if apart(plain, moved) < 0.001 or apart(moved, again) > 1e-6: continue
        p.do(8); out = p.run([tone, tone], [value(x.id, to - base, mod=True)]); assert abs(p.get(x.id) - base) < 1e-5, "modulation should leave the parameter where it is"
        p.flush([value(x.id, 0.0, mod=True)])
        # What is remade in the background is heard whenever it's done, so those above may have been alike by chance. What is
        # wrong stays wrong.
        for _ in range(4):
            far = apart(play([value(x.id, to - base, mod=True)]), play([value(x.id, to)]))
            if far < 1e-5: break
        else:
            if apart(play([value(x.id, to)]), moved) > 1e-6: continue
        assert far < 1e-5, f"modulating {x.name.decode()} should sound like setting it, and is off by {far:.6f}"
        print(f"  modulating {x.name.decode()} sounds like setting it"); return
    print("  modulation: no parameter to try it with")

def notes(p, tone):
    """The ways a host has to begin and to end a note."""
    if not p.takes_notes: return
    quiet = [0.0] * len(tone)
    def play(on, off):
        p.do(8); out = p.run([quiet, quiet], on)
        for k in range(12): out += p.run([quiet, quiet], off if k == 3 else [])
        return out
    midi = lambda *b: event(Midi, 10, 0, port=0, data=(C.c_uint8 * 3)(*b)); chord = [note(True, 60, id=4), note(True, 64, id=5)]
    want = play(chord, [note(False, 60), note(False, 64)]); hangs = play(chord, []); vel = 100 / 127
    if apart(play(chord, []), hangs) > 1e-6: print("  notes: it never sounds the same twice, so only that they work was tried"); return
    everyone = lambda kind, **more: event(Note, kind, 0, **{**ANY, **more}, velocity=0.8)
    same = {"ended by their ids": (chord, [everyone(1, note_id=4), everyone(1, note_id=5)]), "ended all at once": (chord, [everyone(1)]), "ended by channel": (chord, [everyone(1, channel=0)])}
    for how, (on, off) in same.items():
        # The checks before this one may have left something to be remade in the background. What is wrong stays wrong.
        for _ in range(5):
            if (far := apart(play(on, off), want)) < 1e-6: break
            want = play(chord, [note(False, 60), note(False, 64)])
        else: raise AssertionError(f"notes {how} should sound the same, and are off by {far:.6f}")
    a, b = play([midi(0x90, 60, 100)], [midi(0x80, 60, 0)]), play([note(True, 60, vel)], [note(False, 60, 0.0)]); assert apart(a, b) < 1e-6, "MIDI should sound the same"
    a, b = play([midi(0x90, 60, 100)], [midi(0xB0, 123, 0)]), play([note(True, 60, vel)], [note(False, 60, 0.0)]); assert apart(a, b) < 1e-6, "all notes off should end them"
    ends = "a held note goes on" if apart(want, hangs) > 0.0001 else "its notes end by themselves"
    print(f"  notes end by id, by channel, all at once, and by MIDI; {ends}")

def main():
    p = Plugin(sys.argv[1])
    print(f"{p.about.name.decode()} ({p.about.id.decode()}: {', '.join(p.features)}), {p.count} CLAP plugin(s) in the file")
    p.start(); n = 512; tone = [math.sin(i * 0.05) * 0.5 for i in range(n)]
    ev = [note(on, k, 0.8, 0 if on else 400) for on in (True, False) for k in (36, 60)] if p.takes_notes else []
    first = [p.run([tone, tone], ev if k == 0 else []) for k in range(8)]; assert all(math.isfinite(v) for b in first for c in b for v in c)
    p.do(8); again = [p.run([tone, tone], ev if k == 0 else []) for k in range(8)]; far = max(apart(a, b) for a, b in zip(first, again))
    print(f"  after a reset it sounds as it did at first: off by {far:.6f}")
    # The song may stop, jump and change its speed in the middle of a block, or not be there at all.
    song = lambda at, beat, tempo, on: event(Transport, 9, at, beats=int(beat * 2**31), seconds=int(beat * 60 / tempo * 2**31), tempo=tempo, num=3, den=4)
    t = song(0, 7.5, 120.0, True); t.flags = 1 | 2 | 4 | 8 | 16; u = song(100, 2.0, 90.0, True); u.flags = 1 | 2 | 8 | 16; u2 = song(n, 2.0, 90.0, True); u2.flags = 16
    assert all(math.isfinite(v) for c in p.run([tone, tone], [u, u2] + ev, transport=t) for v in c)
    if p.sent: print(f"  sends {len(p.sent)} events")
    modulation(p, tone); notes(p, tone); known = []
    if "--like" in sys.argv:
        v = host.Plugin(sys.argv[sys.argv.index("--like") + 1]); alike(p, v, tone); v.stop()
        if "--window" in sys.argv: known = known_spots(v)
        v.close()
    assert not p.load(b"nonsense that isn't a session")
    if not p.instrument:
        p.stop(); two = U(2); assert p.of("audio-ports-config", 2, B, (U, 2)), "mono in and stereo out should be fine"
        p.start(); mono = [p.run([tone], ev) for _ in range(6)]; p.stop(); assert p.of("audio-ports-config", 2, B, (U, 0)); p.start()
        both = [p.run([tone, tone], ev) for _ in range(6)]; assert max(apart(a, b) for a, b in zip(mono, both)) < 1e-6, "mono in should sound like the same on both sides"
        assert not p.of("audio-ports-config", 2, B, (U, 1)), "it plays, so its channels should stay"
    presets = p.presets()
    if presets:
        before = p.save(); seen = set()
        for name, key in presets: assert p.load_preset(key), f"{name} doesn't load"; seen.add(p.save())
        assert p.asked.count("preset") == len(presets) and not p.load_preset(b"nonsense"); p.load(before)
        print(f"  {len(presets)} presets in the host's browser: {', '.join(n for n, _ in presets[:4])}{', ...' if len(presets) > 4 else ''}")
    chord = (48, 52, 55, 60) if p.takes_notes else (); dear = lambda: not p.instrument and small >= loud * 1.5 + 0.0002
    # Something else on the computer can get in the way of one of them, but not every time.
    for _ in range(4):
        loud = p.cost(notes=chord); small = p.cost(quiet=True)
        if not dear(): break
    print(f"  cost: {loud * 100:.3f} % of one core, and {small * 100:.3f} % for sound too quiet to hear"); assert not dear(), "tiny numbers should cost no more"
    if "--window" in sys.argv:
        p.stop(); e = Pane(p); moves = []
        for x, y, reach in known + spots(e):
            e.log.clear(); e.drag(x, y, x, y - reach, sure=(x, y, reach) in known[:1]); moves = [l for l in e.log if l[0] == "set"]
            if e.log: assert e.log[0][0] == "begin" and e.log[-1][0] == "end", f"the host should hear where a move begins and ends, and heard {e.log[:4]}"
            if moves: break
        if moves: assert abs(p.get(moves[-1][1]) - moves[-1][2]) < 1e-4, "the host should hear where the parameter is"
        # The same while it plays, where the host hears of it along with the sound.
        if moves:
            # What is left of the drags before has to be through by then.
            quiet = time.monotonic() + 0.3
            while not p.timers and time.monotonic() < quiet: e.beat()
            e.beat(2); p.start(); e.plays, kinds = True, []
            # Any control will do. That one may be at its end by now, or a menu, which only answers where it has an item.
            for a, b, way in [(x, y, -1), (x, y, 1)] + [(a, b, way) for a, b, _ in known[1:] for way in (-1, 1)] + [(a, b, 1) for a, b in host.places(e)]:
                e.drag(a, b, a, b + 30 * way); end = time.monotonic() + 2
                while True:
                    p.run([tone, tone]); kinds += [s.type for s in p.sent if s.type in (5, 7, 8)]
                    if not kinds or kinds[-1] == 8 or time.monotonic() > end: break
                    e.beat()
                if kinds: break
            e.plays = False; assert kinds[:1] == [7] and kinds[-1:] == [8], f"edits should come with the sound, and were {kinds}"
            p.stop()
        print(f"  window: {e.w} x {e.h}, {f'a drag at {(x, y)} moved a parameter {len(moves)} times' if moves else 'no drag moved a parameter'}")
        for _ in range(30):
            if (colors := e.picture(sys.argv[sys.argv.index("--window") + 1])) > 2: break
            e.beat(2); time.sleep(0.1)
        assert colors > 2, f"the window shows {colors} colors"
        if p.of("gui", 6, B):
            w, h = e.w, e.h
            if sys.platform != "darwin": assert p.of("gui", 4, B, (D, 1.5)) and abs(e.w - w * 1.5) <= 1 and e.size() == (e.w, e.h), "it should grow with the screen's scale"; e.beat(2); assert p.of("gui", 4, B, (D, 1.0))
            e.resize(w + 40, h + 30); e.beat(2); assert e.size() == (w + 40, h + 30)
        e.close(); second = Pane(p); second.beat(3); second.close(); print("  closes, and opens again")
    p.close(); p.entry.deinit(); print("  freed")

if __name__ == "__main__":
    faulthandler.dump_traceback_later(200, exit=True)
    try: main()
    except AssertionError as e:
        if not str(e): raise
        sys.exit(f"  FAILED: {e}")
