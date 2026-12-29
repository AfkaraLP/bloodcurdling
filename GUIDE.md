# The guide

VST3 and CLAP plugins in Blood. A plugin is a struct, its parameters are a struct, and the compiler plays it before it lets you ship it.

```sh
mise install
mise run new tape_echo             # or: mise run new my_synth instrument gpu
mise run check tape_echo           # types, fuzzing, its tests, a picture, the cost
mise run listen tape_echo song.wav # hear it, no host needed
mise run install tape_echo         # to where hosts look for plugins
```

`plugins/tape_echo/src/tape_echo.blood` is the whole plugin. `entry.blood` beside it is fixed glue, and `tests.blood` is for tests.

Every function there is, with its signature and a line about it: `mise run api dsp` for sound, `panel` for the window, `vst` for the plugin itself. `mise run api Note` shows whatever has that in its name.

## A plugin

```blood
pub type Level = f32 where self >= -60.0 && self <= 12.0

@derive(Copy, vst.Params)
pub struct Params {
    @vst.Params(default: "-6 dB")
    level: Level
}

@derive(vst.Fuzz)
pub struct Gain { params: Params, gains: [dsp.Smooth; 2] }

impl vst.Plugin<Params> for Gain {
    fn info() -> vst.Info { vst.Info { name: "Gain", vendor: "Me" } }
    fn new(setup: vst.Setup, params: Params) -> Self {
        let gain = dsp.Smooth.new(setup.rate, 0.01, dsp.gain(params.level))
        Gain { params, gains: [gain, gain] }
    }
    fn process(mut plugin: Self, mut io: vst.Block) {
        let g = dsp.gain(plugin.params.level)
        io.map { channel, x => x * plugin.gains[channel].next(g) }   // glides, so no clicks
    }
}

/// The window: a control for every parameter, until you write a `draw`.
@derive(Copy)
pub struct Face {}
impl panel.Panel for Face { fn new() -> Self { Face {} } }
```

`event`, `grid`, `latency` and `tail` are optional. The framework updates `params` just before a change takes effect, and cuts the block there: notes and song steps land on their exact frame, parameters on the 16-frame step before. `process` may be called with any number of frames.

**A parameter jumps from one value to the next, and a jump in loudness clicks.** `dsp.Smooth` glides there: one for each channel, asked for its `next` on every frame.

`mise run new` also writes an `id` into `info`. Hosts and songs know the plugin by it, so keep it for good, and the name and vendor are free to change. When you copy a plugin, give the copy another.

### Parameters

| Field | Control |
|---|---|
| `type X = f32 where self >= A && self <= B` | a range, with `@vst.Params(default: "...")`: the compiler takes `x: X = X(0.5)` for whole numbers only |
| `type X = u32 where self >= A && self <= B`, or `i32` | whole steps, `count: X = X(3)`, or `@vst.Params(default: "-3 st")` for a unit |
| `bool` | a switch, `on: bool = true` |
| an enum with `@derive(Copy, Eq, vst.Choice)` | a list, `mode: Mode = .Warm`. `Eq` is for comparing it with `==`. `@vst.Choice(name: "1/8 D")` on a value names it |
| `vst.Length` | a list of note lengths, `time: vst.Length = .Eighth` |
| a struct with `@derive(Copy, vst.Params)`, or an array of them | a group: `bands: [Band; 4]` makes "Bands 1 Freq" and so on |

The unit comes from the default: dB, Hz, kHz, ms, s, %, st, ct, °, :1, beats, or a key such as `"C3"` (60) for a whole number. Values are kept in one unit each: **times in seconds, 100 % as 1.0, hertz**. Other settings: `curve: .Log`, `name: "Colour"`, and `id: "old_field"` to keep saved sessions working after renaming a field. `Params.Id.Level` names a parameter in UI code, `vst.at(Params.Id.Bands, 2, Band.Id.Freq)` one in an array of groups, and `vst.within(Params.Id.Amp, Amp.Id.Attack)` one in a single group. Deeper ones go from the outside in: `vst.at(Params.Id.Ops, 2, vst.at(Op.Id.To, 1, Route.Id.Amount))`. To start a group elsewhere, write a function: `bands: [Band; 4] = my_bands()`, with `Band { freq: Freq(80.0), ..vst.Params.start<Band>() }`.

`@vst.Params(names: "Kick, Snare") drums: [Drum; 2]` makes "Kick Decay" out of "Drums 1 Decay". For a row of single values, use a struct with one field that has no name:

```blood
@derive(Copy, vst.Params)
pub struct Step { @vst.Params(default: "0 %", name: "") level: Percent }
// "Step 1" to "Step 16":
@vst.Params(name: "Step") steps: [Step; 16]
```

A range is its own type, and Blood doesn't turn one into another by itself. Read each into a number first: `let x: f32 = p.contact`. `(p.low, p.high)` is not an `(f32, f32)`, and an `if` can't give either `p.low` or `1.0`. The other way, `Contact(x)` traps if `x` is out of range, and `Contact.check(x)` gives an `Option`.

An array field such as `[dsp.Filter; 2]` takes `[f, f]` or `[f; 2]`. `[f for _ in 0..2]` makes a `Vec`, which is what longer buffers should be.

### Presets

What differs from the start, written as people would type it. Hosts list them after "Default", which is how the plugin starts, and `ui.presets(rect)` is a menu for the window:

```blood
fn presets() -> Vec<vst.Preset> {
    [
        vst.Preset { name: "Glass", set: ["Wave=Triangle", "Cutoff=5 kHz", "Sustain=0 %"] }
        vst.Preset { name: "Rubber Bass", set: ["Wave=Square", "Cutoff=180 Hz", "Decay=200 ms"] }
    ]
}
```

The compiler refuses a misspelled name or a value out of range. `keeps: [..]` sets what [isn't a parameter](#what-isnt-a-parameter). A preset without it brings that back to how it was at first.

Presets that people keep as files are up to the panel. `ui.find_files("my-synth/presets", ".patch")` reads a folder below the one for the user's data on a thread of its own, `ui.take_files()` has the files in a later drawing, `ui.presets_and(rect, names)` lists them after the plugin's own and says which was picked, and `ui.show_folder("my-synth/presets")` opens the folder.

### Notes, sidechain, meters, tempo

- `role: .Instrument` in `Info`, or `takes_notes: true` for an effect. `vst.Voices` handles polyphony, the pedal, stealing, and mono with legato (`limit(1)`): implement `vst.Voice`, as `new my_synth instrument` shows. An instrument's block starts out silent, so add to it with `io.add`, or return early.
- `bends_notes: true` lets every held note bend on its own (MPE). `vst.Voice` gets them in `bend(lane, semitones)`, and `event` as `.NoteBend`.
- `controllers: true` hears every MIDI controller with its channel, as `Event.Controller { number, amount, channel }`: knobs on a keyboard, or a bend for each channel (number 129).
- `sidechain: true`, then `io.side(channel)`.
- `sends_notes: true`, then `io.play(0, vst.Note { note, velocity, lasts: io.frames_in(0.25) })`, in `event` or `process`. It ends the note by itself, and with `after: frames` it starts later. `io.send(frame, event)` sends anything else.
- **In time with the song:** `grid` says how far apart the steps are, and each one arrives as an event on its frame. Swing, loops, jumps and gliding tempos are taken care of:

  ```blood
  fn grid(plugin: Self) -> Option<vst.Grid> { .Some(vst.Grid { beats: plugin.params.rate.beats(), swing: plugin.params.swing }) }
  fn event(mut plugin: Self, mut io: vst.Block, event: vst.Event) {
      if event is .Step { number, .. } { plugin.hit(vst.nth(number, 16)) }
  }
  ```

  `always: true` keeps it going while the song is stopped. For rows that each have their own rate, answer `grids(plugin, index)` instead: `.Step { number, grid }` says which row it was.
- `io.peak(Meter.Level, x)` shows the largest value since the window last looked, `io.dip` the smallest, `io.meter` simply the last. `Meter` is a `vst.Choice` enum, and `ui.level(Meter.Level)` reads it.
- `io.mark([pitch, pan, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])` tells the window that something happened, such as a grain that started. A meter only has its latest value, and `ui.marks()` hands out every mark once, in order.
- `io.is_watched()`: whether the window is open. Skip the spectrum if not.
- `io.transport()` has the tempo and song position, and `io.transport().seconds(p.time.beats())` turns a `vst.Length` into a time.

### Samples, and work that takes long

`sounds: 1` (up to 64) in `Info` gives the plugin a slot for a whole sound: a sample, an impulse response, a wavetable. `prepare` fills it, and may allocate and take its time. While the plugin plays, that is **in the background**. Before it plays, the host waits for it:

```blood
fn prepare(setup: vst.Setup, slot: u64, params: Params, kept: [f32], move file: Option<vst.Sound>) -> vst.Sound {
    let s = move file ?? my_own_pluck(setup.rate)
    normalized(s)
}
```

- `file` is the WAV file somebody picked, with its own `rate`, or `None`. A slot needn't be about files at all: a reverb can work out its impulse response there, and a synth its wavetables from the `kept` numbers that somebody drew.
- `io.sound(0)` is what `prepare` made, in `event` and `process`. `Event.Sound { slot }` says that a new one has arrived. Until then the old one stays, and afterwards `io.sound_before(0)` still has it for about two seconds, to fade from one to the other.
- What `prepare` finds out about a sound, such as where its hits are, can travel with it: `vst.Sound { found: hits, ..s }`, and later `io.sound(0).found`.
- To hand a sound to a function that takes `[f32]`, say `io.sound(0).channel(0)`. `io.sound(0).samples` would copy all of it on every call.
- `remakes` says which parameters it depends on, and `prepare` runs again when they change. For any other reason, ask with `io.prepare(0)`. An `Event.Sound` always follows, one for several that were asked for in a row:

  ```blood
  fn remakes(slot: u64, was: Params, now: Params) -> bool { was.size != now.size || was.reverse != now.reverse }
  ```

  Turning such a knob brings many in a row, each in place of `sound_before`. For a long fade, ask for the next when the last is over.
- `ui.file(rect, 0)` shows the wave, and lets people pick a file from a list on a click. To draw something else than its loudness, answer `fn picture(slot: u64, sound: vst.Sound) -> Vec<f32>` with the numbers, and read them with `ui.picture(0)`. `ui.file_line(rect, 0)` is only the name to click on, to go with a drawing of your own.

### What isn't a parameter

A curve drawn in the window, a learned noise profile: what belongs in the song but isn't a knob. Say how many numbers it takes, and the framework saves them and carries them between the window and the audio. Old songs still load if you add more at the end:

```blood
fn info() -> vst.Info { vst.Info { name: "Scribble", vendor: "Me", keeps: vst.Kept { count: 256, low: -1.0, high: 1.0 } } }
fn kept_at_first(index: u64) -> f32 { dsp.sine(index.to_f32() / 256.0) }
```

- The plugin reads `io.kept(i)` or `io.all_kept()`, and writes `io.keep(i, x)`.
- The window does the same with `ui.kept(i)` and `ui.keep(i, x)`.
- `Event.Kept { first, count }` arrives before the first sound, and at the start of a block when the window or a session changed some, all of them between those places. The sound waits for what you do there. If it's more than a little, call `io.prepare(0)` and do it in `prepare`, which sees the numbers too.

There can be 1,048,576 of them, ten seconds of stereo sound.

### Sound

`mise run api dsp` lists it all: filters (`low_pass`, `bell`, shelves...), `Delay`, `Osc`, `Lfo`, `Noise`, `pan`, `Envelope`, `Follower`, `Smooth`, `Limiter`, `Crossover`, `Fft`, and `Twice`/`Four` for oversampling. For a delay that glides over more than a fraction of a second, `Glide` and `delay.read_far` stay exact. `dsp.wide` has the same parts eight at a time.

- **Waves of your own:** `dsp.wavetable(cycles, waves)` in `prepare`, and `dsp.wide.WaveOsc` plays it, fading between the waves, without high notes folding back.
- **A room or a cabinet:** `dsp.response(xs, file.rate, setup.rate)` in `prepare`, and a `dsp.Convolver.new(setup.rate, 10.0, ch)` for each channel plays up to ten seconds of it, or any other length, without latency. `dsp.resampled` gets any other file to the plugin's rate.
- **Changing frequencies:** `Spectral` hands them out, `s.next(x) { bins => ... }`, or, when the change needs the rest of the plugin, `s.step(x)` and then `if s.is_ready() { ... s.bins ... }`.
- **Showing them:** `dsp.Analyzer` turns sound into a row of levels to put in meters, `ui.levels` gets the row back in the window, and `panel.along` reads it as a curve. `dsp.hz_at` and `dsp.place_of_hz` are the graph's scale.

## Fast by default

The synth that `mise run new my_synth instrument` makes plays 8 notes in about 0.2 % of one core. Most important first:

1. **Work on eight notes at once.** One note's oscillator, filter and envelope each wait for the step before, so the processor idles. Eight notes don't wait for each other. Make the voice a group: `fn lanes() -> u64 { 8 }`, with fields from `dsp.wide` and `simd<f32, 8>`. With unison, the eight can also be the voices of one note.
2. **Work things out once per block, not per sample.** `Adsr.steps(rate)`, `note_hz`, and filter settings that don't move belong above the frame loop. So do divisions: multiply by `1.0 / rate`. What does move, but slowly, can wait: `if plugin.slow.due(16) { .. }`, with a `dsp.Every` in the plugin, is true on every 16th frame however the host cuts its blocks.
3. **Use `dsp.sine`, `dsp.exp2`, `dsp.log2`, `dsp.gain`** rather than `sin()`, `exp()`, `ln()` in the loop. The compiler checks how close they are.
4. **Loop over the voices with `for v in mut plugin.voices.all`,** and skip those where `vst.is_silent(v)`. The loop can use the rest of the plugin, which a closure can't.
5. **In your own `simd` code,** avoid `.to_i32()`, `.floor()` and `if` per lane. `dsp.wide.pick(a < b, x, y)` chooses without a branch, and `a.fma(b, c)` does `a * b + c` in one step. `x.lane(i)` reads one of the eight, `x.to_array()` all of them, and `std.simd.f32x8.load_slice(xs, at)` takes eight in a row from a list.
6. **Make every buffer in `new`, and change it in place.** `check` refuses a plugin that allocates later. `let held = plugin.held[ch]` is free to read from, but changing `held` copies all of it: pass `mut plugin.held[ch]` to a function instead.

`mise run speed NAME` measures, also in silence, and the window while it plays. `mise run profile NAME` shows which of your lines the time goes to. Measure first.

## Fuzzing

**By types and effects, for every input:** a plugin does no I/O, takes no lock, reads no clock, and never sees a parameter out of range.

**By playing it:** it didn't allocate or trap, made no NaN or infinity, didn't blow up, sounded the same however blocks were cut, and saved what it loaded. Twice:

- The *compiler* plays 6 ms: three sets of parameters, noise, a chord, a pedal. A plugin that fails can't be built, by any command.
- *`mise run check`, `build` and `install`* also play it natively for a minute of sound or so, with every pair of parameters at its extremes, settings at random, what it [keeps](#what-isnt-a-parameter) at its limits, blocks from 1 to 4096 frames, 24 keys at once, and a song that stops and jumps back. **`blood check` and `blood build` on their own skip this one, so ship with `mise run build` or `install`.**

When something fails, you get the fact, your line, the frame and the settings, and of those the few that it takes. If it sounds different when blocks are cut, you also get the frame where that begins, which may be long before it's heard. Each fact is a constant, such as `Gain_BLOCK_SIZE_IS_INAUDIBLE`: `.Holds`, `.NotPlayed` with `huge`, or `.Waived`.

**It is evidence, not a proof,** and clicks and wrong pitches pass, so listen, and [test](#testing-your-own-plugin) what matters. `check` also warns about a wrong `tail` or `latency`, notes that never end, and what `Info` forgot to ask for.

- `@vst.Fuzz(huge: true)`: the compiler doesn't play it, and the native run does it all. The compiler has 64 MB for everything the plugin makes and copies, and patience for some 400,000 simple steps in `new`. Wavetables, two spectrum analyzers, loopers, samplers, long delays and reverbs need this.
- `@vst.Fuzz(heavy: true)`: the compiler plays a third as much, for a plugin that takes it too many steps.
- `@vst.Fuzz(loud: true)`: the limit for "blows up" is +240 dB rather than +80, for an equalizer whose bands can stack up.
- `@vst.Fuzz(block_size_matters: true)` waives the block-size fact for a plugin that needs to. A synthesizer usually fails it because a voice didn't start over. When `key.fresh`, restart what belongs to the lane: oscillator, filter. When `key.first`, restart what the eight lanes of a group share: noise, a `dsp.Every`, a `dsp.Smooth`.

If a plugin traps in a host, it passes sound through until restarted, and the reason is on stderr.

## Testing your own plugin

In `src/tests.blood`, as tests beside the plugin make every run ten seconds longer:

```blood
test "12 dB is four times as loud" {
    let r = vst.Rehearsal.new<Gain, Params>(48000.0, 2)
    r.set(Params.Id.Level, 12.0)
    let out = r.play(4800) { frame, channel => 0.1 }
    assert (vst.peak(out[0]) - 0.398).abs() < 0.001
}
```

For a sidechain, `r.play_with_side(4800, { frame, channel => 0.5 }) { frame, channel => 1.0 }`. **The song plays from the start unless you say `r.song_plays(false)`**, at 120 in 4/4. `tempo`, `time_signature(3, 4)`, `song_at(beat)` and `song_loops(from, to)` change that. It also has `press`, `release`, `event`, `bypass`, `watch`, `sent`, `meter`, `keep`, `kept`, `load` (a sound for a slot), `latency` and `tail`, and `Rehearsal.in_blocks` for blocks longer or shorter than 256.

`mise run test gain` runs them all, and `mise run test gain twice as loud` only those with these words in their title. That also shows what a `dbg(x)` prints, in the plugin or in the test.

To measure: `vst.peak(xs)`, `vst.loudness(xs)`, `vst.strength(xs, 440.0, rate)` for one frequency, and `vst.cents_off(xs, 440.0, rate)` for how far out of tune it is.

## The window

`panel` is a small immediate-mode UI: `draw` runs when something moved, and `ui.knob(rect, Params.Id.Drive)` is a working knob. Lay out by cutting rectangles. Widgets: `knob`, `slider`, `toggle`, `choice` (buttons, or a menu if they don't fit), `menu`, `control` (picks one), `controls` (all of them), `meter`, `curve`, `file`, `presets`, `text`, `card`, `group` (a card with a heading, whose knobs leave the group's name out). Most have a twin ending in `_at` that takes a number, for loops. `mise run look echo out.png` draws the window to a file, after a second of sound, or `seconds=5`. `mouse=100,40` clicks first, `mouse=100,40,100,20` drags, and `mouse=100,40,2` turns the wheel.

`ui.label(id, "Thresh")` gives a knob another name, and `""` none.

**Letters that belong to the surface:** `ui.canvas.relief(.Cut)` engraves the text and boxes after it, `.Raised` lets them stand out, `.Printed` lays ink on it, and `.Flat` is as ever. `Theme { words: .Cut }` does so for every control's own words.

Build your own from `ui.canvas`. Between `ui.clip(rect)` and `ui.unclip()` nothing is drawn outside of `rect`. `ui.turn(rect, id)` makes any rectangle behave like a knob, with fine drag, wheel and double click, and `ui.normal(id)` says how far it's turned. `ui.drag` is for anything else, with a name for each, and `ui.drag_within` for a small handle on a large graph:

```blood
if ui.drag("threshold", graph) is .Some(d) { ui.change(Params.Id.Threshold, d, d.x * 60.0 - 60.0) }
```

The drag also has `d.at`, the place on the panel, and `d.twice` for a double click. `ui.mouse()` is where the mouse is. Whoever asks first gets a press, and `ui.drag_behind(name, rect)` what nothing else took, for a background.

`ui.canvas.line`, `path`, `curve`, `area` (below a curve), `polygon`, `glow`, `disc`, `arc` and the rest are in `mise run api panel`. `ui.canvas.image(rect, pixels, width, height)` stretches a picture of your own over `rect`, which has `ui.canvas.pixels_in(rect)` pixels. This all runs on the thread that the host draws its own windows with, so keep such a picture in the panel's struct, and only make it again when it changed. `mise run profile NAME window` shows where the time goes.

**On the graphics card:** for a window that moves all the time, is large, or shows what no shape can. `mise run new NAME effect gpu` starts one, and [docs/systems.md](docs/systems.md#on-the-graphics-card) moves one there. `draw` stays as it is and takes a millisecond at any size. And a struct can be a shader in WGSL, which reads its fields:

```blood
@derive(Copy, gpu.Look)
@gpu.Look(wgsl: r"
fn shade(uv: vec2f, px: vec2f) -> vec4f {
    let far = length(uv - 0.5) + 0.1 * fbm(uv * 4.0 + frame.time, 3);
    return vec4f(params.tint.rgb, smoothstep(params.level, 0.0, far));
}")
pub struct Halo { level: f32, tint: panel.Color }

gpu.paint(mut ui, rect, Halo { level: ui.level(Meter.Out), tint: ui.theme.accent })  // in draw
```

`gpu.paint_along(mut ui, from, to, wide, look)` does the same along a line, such as a string. `ui.canvas.rest()` says that what was drawn so far rarely changes: the card then keeps a picture of it, so a scene may be as costly as it likes and is still drawn once.

A misspelled name doesn't compile, and `check` finds the rest. More in `mise run api Look`. Without a card, `gpu.paints(ui)` is false.

`ui.params<Params>()` has all the settings as the plugin sees them, and `ui.rate()` the sample rate, so a filter's curve can be drawn with the code that filters.

Whenever a meter changes or `ui.animate()` asks for it, the whole window is drawn again, up to 60 times a second, or `ui.redraw_at_most(30)`.

`ui.follow(id, d, d.x)` puts the parameter where the mouse is, along its own curve. `ui.set` is for clicks. `ui.play(36, 0.8)` holds a key down for as long as it's called.

**Testing it:** `panel.Rehearsal` is the window without a screen. Places are the ones `draw` lays out with:

```blood
test "the graph moves the threshold" {
    let w = panel.Rehearsal.new<Face, Gate, Params>()
    w.press(100.0, 60.0)
    w.drag_to(100.0, 20.0)
    w.release()
    assert w.value(Params.Id.Threshold) > -20.0
}
```

It also has `click`, `double_click`, `wheel`, `write` (types into a clicked value), `load` (a file) and `set`, and `w.edits` is what the host heard.

**Another UI than `panel`:** see [docs/systems.md](docs/systems.md#a-ui-of-your-own).

## Tools

`new api check test build validate install export why params speed profile render listen look`, all with `mise run`. Parameters are set by name, and the world around the plugin the same way:

```sh
mise run render echo drums out.wav "Feedback=80 %"
mise run render my_synth out.wav notes=C3:2,E3+G3v0.3@2.5:1,pedal@2:3 velocity=0.8 wheel=1 bend=-1 tempo=90 rate=96000
```

`render` says how loud it got, each octave's level, and the overtones of a single note. Instead of a file there is `tone`, `sweep`, `noise`, `click`, `chord` and `drums`. `E3+G3v0.3@2.5:1` is two keys, struck at 0.3, 2.5 seconds in, for one second. Plain `notes=48,60,64` come one after another and then together, and `notes=none` is for a plugin that plays by itself. `side=kick.wav` goes to the sidechain, `preset="Glass"` starts from a preset, `load=kick.wav` (or `load1=`, for the second slot) picks a file, and `keep=1,0,0.5` or `keep=melody.txt` sets what the plugin keeps. `look` takes all of these too: `mise run look echo in.wav out.png`. `speed` takes the rest, and `mouse=20,30,90,30` to drag in the window meanwhile.

`"Feedback=0 %@1.5"` moves a knob after 1.5 seconds, and `seconds=8` sets the length. An arpeggiator can play a synth:

```sh
mise run render my_arp silent.wav notes=C2,G2,C3 sent=arp.mid
mise run listen my_synth midi=arp.mid
```

**Compare and search with one command, not a loop.** `|` and `*` render side by side and print a table. Without out.wav, that's all:

```sh
mise run render my_synth out.wav "preset=*" notes=C3:2       # out-Glass.wav, ...
mise run render my_synth notes=C3:2 "Tone=0 %|50 %" "BITE=2|3|4"
mise run render my_synth out.wav notes=C3:3 like=real.wav "Tone=0 %..100 %" BITE=1..6
mise run speed my_synth "preset=*"
```

`BITE` is any `const BITE: f32 = 3.4` in your source. After the first time, neither new values nor edits of it compile anything. `like=` shows how far you are from a recording: octaves over time, overtones, how they fade, width. A range is searched for what comes closest, also to several: `"notes=C1:3|C5:3" "like=low.wav|high.wav"`.

Hosts keep a plugin's code until they end, so restart them after an install.

## Examples

The tasks take the names in `examples/` too. Small: `gain`, `tremolo` (song time, presets), `echo`, `beep` (one note), `arp`, and `xy_filter` (own control). Large: `catgut`, `guignol`, `sanguine` (pixels), `ectoplasm` (`gpu`), `autopsy` (files), `bonebox` (kept numbers), `mausoleum` (`prepare`), `tetrad` (groups), `rime` (`RealFft`).

## Where Blood is strict

- `c.tick(c.cords(x))` is refused when both change `c`. First `let y = c.cords(x)`.
- Only floats have `a.max(b)`. Whole numbers: `std.num.max(a, b)`.
- `priv` is for one file. Tests in theirs see only `pub`.
- There is no `let l = mut c.lines[i]`. Change `c.lines[i].at`, or pass `mut c.lines[i]`.
- Only a tuple comes apart, `let (l, r) = pair`: not an array, nor the pairs in `for x in mut pairs`.
- `Self` is only for `impl`: `fn Voice.hit(mut v: Voice)`.
- A list of plain numbers needs a type, `[30.0f32, 60.0]` or `[0.0f32; 128]`, and one that grows says so: `let xs: Vec<f32> = [0.0]`.
- `xs.pop()` can fail: `if (try xs.pop()) is .Ok(x) { .. }`.
- In an `if`, a closure goes in the parentheses: `if xs.any({ x => x > 1.0 }) { .. }`.

## Limits

- VST3 and CLAP, on Linux, macOS and Windows, and `export` builds for all three: [docs/systems.md](docs/systems.md). Every build makes both, and there is nothing to do for it: [what differs](docs/systems.md#vst3-and-clap). REAPER on Linux plays both. Other real DAWs have hardly been tried.
- 32-bit audio, mono or stereo, and mono into stereo: the plugin then starts from the same on both sides. At most 512 meters.
- Plugins live in this workspace, and their manifest needs `Dep { name: "vst", allow_ffi: true }`, which `new` writes. Blood doesn't let a downloaded package call C.
- Files are WAV only. A session holds the path, so a moved file has to be picked again.
- `latency` may change with a parameter, and hosts then restart the plugin.
