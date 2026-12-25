# The guide

VST3 plugins in Blood. A plugin is a struct, its parameters are a struct, and the compiler plays it before it lets you ship it.

```sh
mise install
mise run new tape_echo             # or: mise run new my_synth instrument
mise run check tape_echo           # types, and a minute of fuzzing
mise run listen tape_echo song.wav # hear it, no host needed
mise run install tape_echo         # to where hosts look for plugins
```

`plugins/tape_echo/src/tape_echo.blood` is the whole plugin. `entry.blood` beside it is fixed glue.

Every function there is, with its signature and a line about it: `mise run api dsp` for sound, `panel` for the window, `vst` for the plugin itself. `mise run api Note` shows all about whatever has that in its name. The sources have nothing more to tell.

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

**A parameter jumps from one value to the next, and a jump in loudness clicks.** `dsp.Smooth` glides there: one for each channel, asked for its `next` on every frame. Nothing checks this for you.

`mise run new` also writes an `id` into `info`. Hosts and songs know the plugin by it, so keep it for good, and the name and vendor are free to change. When you copy a plugin, give the copy another.

### Parameters

| Field | Control |
|---|---|
| `type X = f32 where self >= A && self <= B` | a range, with `@vst.Params(default: "...")`: the compiler takes `x: X = X(0.5)` for whole numbers only |
| `type X = u32 where self >= A && self <= B`, or `i32` | whole steps, `count: X = X(3)`, or `@vst.Params(default: "-3 st")` for a unit |
| `bool` | a switch, `on: bool = true` |
| an enum with `@derive(Copy, vst.Choice)` | a list, `mode: Mode = .Warm`. `@vst.Choice(name: "1/8 D")` on a value names it |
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

A range is its own type, and Blood doesn't turn one into another by itself. Read it into a number first: `let x: f32 = p.contact`, then `voice.contact = x`. The other way, `Contact(x)` traps if `x` is out of range, and `Contact.check(x)` gives an `Option`.

An array field such as `[dsp.Filter; 2]` takes `[f, f]` or `[f; 2]`. `[f for _ in 0..2]` makes a `Vec`, which is what longer buffers should be.

### Presets

What differs from the start, written as people would type it. Hosts list them, and `ui.presets(rect)` is a menu for the window:

```blood
fn presets() -> Vec<vst.Preset> {
    [
        vst.Preset { name: "Glass", set: ["Wave=Triangle", "Cutoff=5 kHz", "Sustain=0 %"] }
        vst.Preset { name: "Rubber Bass", set: ["Wave=Square", "Cutoff=180 Hz", "Decay=200 ms"] }
    ]
}
```

A misspelled name or a value out of range is refused by the compiler. `keeps: [..]` sets what [isn't a parameter](#what-isnt-a-parameter). A preset without it brings that back to how it was at first.

### Notes, sidechain, meters, tempo

- `role: .Instrument` in `Info`, or `takes_notes: true` for an effect. `vst.Voices` handles polyphony, the pedal, stealing, and mono with legato (`limit(1)`): implement `vst.Voice`, as `new my_synth instrument` shows. An instrument's block starts out silent, so add to it with `io.add`, or return early.
- `bends_notes: true` lets every held note bend on its own, for MPE keyboards and bends drawn on notes. `vst.Voice` gets them in `bend(lane, semitones)`, and `event` as `.NoteBend`.
- `controllers: true` hears every MIDI controller with its channel, as `Event.Controller { number, amount, channel }`: knobs on a keyboard, or a bend for each channel (number 129). Without it there are the wheel, breath, expression, pedal, pressure and bend, from any channel.
- `sidechain: true`, then `io.side(channel)`.
- `sends_notes: true`, then `io.play(0, vst.Note { note, velocity, lasts: io.frames_in(0.25) })`, in `event` or `process`. It ends the note by itself, on time, and with `after: frames` it starts later, however many blocks away that is. `io.send(frame, event)` sends anything else. The host gets it all in time order, and its bypass ends what was sent and lets incoming notes through.
- **In time with the song:** `grid` says how far apart the steps are, and each one arrives as an event on its frame. Swing, loops, jumps and gliding tempos are taken care of:

  ```blood
  fn grid(plugin: Self) -> Option<vst.Grid> { .Some(vst.Grid { beats: plugin.params.rate.beats(), swing: plugin.params.swing }) }
  fn event(mut plugin: Self, mut io: vst.Block, event: vst.Event) {
      if event is .Step { number, .. } { plugin.hit(vst.nth(number, 16)) }
  }
  ```

  `always: true` keeps it going while the song is stopped, for an arpeggiator. For rows that each have their own rate, answer `grids(plugin, index)` instead: `.Step { number, grid }` says which row it was.
- `io.peak(Meter.Level, x)` shows the largest value since the window last looked, `io.dip` the smallest, `io.meter` simply the last. `Meter` is a `vst.Choice` enum, and `ui.level(Meter.Level)` reads it.
- `io.mark([pitch, pan, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])` tells the window that something happened, such as a grain that started. A meter only has its latest value, and `ui.marks()` hands out every mark once, in order.
- `io.is_watched()` says whether the window is open. Skip the spectrum if it isn't.
- `io.transport()` has the tempo and song position, and `io.transport().seconds(p.time.beats())` turns a `vst.Length` into a time.

### Samples, and work that takes long

`sounds: 1` in `Info` gives the plugin a slot for a whole sound: a sample, an impulse response, a wavetable. `prepare` fills it, and may allocate and take its time. While the plugin plays, that is **in the background**. Before it plays the host waits, so that a rendered song has its sounds from the first frame. What would come out the same isn't made twice, and a host that only looks through your plugins never waits:

```blood
fn prepare(setup: vst.Setup, slot: u64, params: Params, kept: [f32], move file: Option<vst.Sound>) -> vst.Sound {
    let s = move file ?? my_own_pluck(setup.rate)
    normalized(s)
}
```

- `file` is the WAV file somebody picked, with its own `rate`, or `None`. A slot needn't be about files at all: a reverb can work out its impulse response there, and a synth its wavetables from the `kept` numbers that somebody drew.
- `io.sound(0)` is what `prepare` made, in `event` and `process`. `Event.Sound { slot }` says that a new one has arrived. Until then the old one stays, and afterwards `io.sound_before(0)` still has it for about two seconds, to fade from one to the other.
- What `prepare` finds out about a sound, such as its tempo or where its hits are, can travel with it: `vst.Sound { found: hits, ..s }`, and later `io.sound(0).found`.
- To hand a sound to a function that takes `[f32]`, say `io.sound(0).channel(0)`. `io.sound(0).samples` would copy all of it on every call.
- A file that changes on the disk is read again when somebody picks it again.
- `remakes` says which parameters it depends on, and `prepare` runs again when they change. For any other reason, ask with `io.prepare(0)`:

  ```blood
  fn remakes(slot: u64, was: Params, now: Params) -> bool { was.size != now.size || was.reverse != now.reverse }
  ```

  Turning such a knob brings many sounds in a row, and each takes the place of `sound_before`. For a fade that is longer than a few milliseconds, ask for the next with `io.prepare(0)` when the last fade is over.
- `ui.file(rect, 0)` shows the wave, and lets people pick a file from a list on a click. It draws how loud each of 256 pieces is. For anything else, such as the cycle of a wavetable, answer `fn picture(slot: u64, sound: vst.Sound) -> Vec<f32>` with the numbers you want to draw, and read them with `ui.picture(0)`. `ui.file_line(rect, 0)` is only the name to click on, to go with a drawing of your own. The session remembers the path, not the sound.

There can be 64 slots.

### What isn't a parameter

A curve drawn in the window, a recorded sound, a learned noise profile: anything that belongs in the song but not in the host's list of knobs. Say how many numbers it takes, and the framework saves them and carries them between the window and the audio, without either waiting. Old songs still load if you add more at the end:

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
- **A room or a cabinet:** `dsp.response(xs, file.rate, setup.rate)` in `prepare`, and a `dsp.Convolver` for each channel plays it: ten seconds and more, without latency, fading from one to the next. `dsp.resampled` gets any other file to the plugin's rate.
- **Changing frequencies:** `Spectral` hands them out, `s.next(x) { bins => ... }`, or, when the change needs the rest of the plugin, `s.step(x)` and then `if s.is_ready() { ... s.bins ... }`.
- **Showing them:** `dsp.Analyzer` turns sound into a row of levels to put in meters, and `ui.level_along` reads such a row as a curve. `dsp.hz_at` and `dsp.place_of_hz` are the graph's scale.

## Fast by default

The synth that `mise run new my_synth instrument` makes plays 8 notes in about 0.2 % of one core of an i5-1135G7, at 48 kHz. An FM synth of 8 notes with 4 operators each, 2x oversampled, went from 9.6 % to 1.4 % with this list.

What made the difference, most important first:

1. **Work on eight notes at once.** One note's oscillator, filter and envelope each wait for the step before, so the processor idles. Eight notes don't wait for each other. Make the voice a group: `fn lanes() -> u64 { 8 }`, with fields from `dsp.wide` and `simd<f32, 8>`. The code reads the same: `v.filter.next(tone, v.osc.next(.Saw, step)) * v.env.next(steps)`. With unison, the eight can also be the voices of one note.
2. **Work things out once per block, not per sample.** `Adsr.steps(rate)`, `note_hz`, and filter settings that don't move belong above the frame loop. So do divisions: multiply by `1.0 / rate`. What does move, but slowly, can wait: `if plugin.slow.due(16) { .. }`, with a `dsp.Every` in the plugin, is true on every 16th frame however the host cuts its blocks.
3. **Use `dsp.sine`, `dsp.exp2`, `dsp.log2`, `dsp.gain`** rather than `sin()`, `exp()`, `ln()` in the loop. They are close to exact for audio, and the compiler checks how close.
4. **Loop over the voices with `for v in mut plugin.voices.all`,** and skip those where `vst.is_silent(v)`. The loop can use the rest of the plugin, which a closure can't.
5. **In your own `simd` code,** avoid `.to_i32()`, `.floor()` and `if` per lane. `dsp.wide.pick(a < b, x, y)` chooses without a branch, and `a.fma(b, c)` does `a * b + c` in one step. `x.lane(i)` reads one of the eight, `x.to_array()` all of them, and `std.simd.f32x8.load_slice(xs, at)` takes eight in a row from a list.
6. **Make every buffer in `new`, and change it in place.** `check` refuses a plugin that allocates later. `let held = plugin.held[ch]` is free to read from, but changing `held` copies all of it: pass `mut plugin.held[ch]` to a function instead.

`mise run speed NAME` measures, also in silence, and the window while it plays. `mise run profile NAME` shows which of your lines the time goes to. Measure first: in that FM synth 61 % was one line.

## Fuzzing

**By types and effects, for every input:** a plugin does no I/O, takes no lock, reads no clock, and never sees a parameter out of range.

**By playing it,** at 48 kHz stereo and 192 kHz mono. In everything that was played, it didn't allocate or trap, made no NaN or infinity, didn't blow up, sounded the same however blocks were cut, and saved what it loaded. That happens twice:

- The *compiler* plays 6 ms (three sets of parameters, noise, a chord, a pedal). A plugin that fails can't be built, by any command. It misses what takes longer to go wrong, and some copies that allocate.
- *`mise run check`, `build` and `install`* also play it natively for a minute of sound or so: every pair of parameters at its extremes, each one alone at both ends, settings at random, what it [keeps](#what-isnt-a-parameter) at its limits, blocks from 1 to 4096 frames, 24 keys at once, three tempos, a song that stops and jumps back, long noise and then silence. It notices every allocation, notes that are only sent in some block sizes, and what grows slowly, such as a delay that feeds back too much. **`blood check` and `blood build` on their own skip this one, so ship with `mise run build` or `install`.** What `blood build` makes says so: hosts show it as "Gain (not fully checked)", or "(never played)" with `huge`. After an edit it takes 5 to 20 seconds, depending on how much there is to compile and play, and longer the first time.

Each fact is a constant you can read, such as `Gain_BLOCK_SIZE_IS_INAUDIBLE`, and says what is known of it once the plugin compiles: `.Holds` in what the compiler played, `.NotPlayed` with `huge`, or `.Waived` if the plugin asked for that. One that fails doesn't compile.

When something fails, you get the fact, your line, the frame and the settings. When block sizes differ, you also get what was played just before. For a NaN, the line is the first one that made something that isn't a number.

**It is evidence, not a proof for every sound.** A trap that needs a rare combination can slip through. Nothing here knows what your plugin should sound like: clicks, wrong pitches and bad sound pass, so listen, and [test](#testing-your-own-plugin) what matters. `check` also warns, without refusing, about a `tail` or `latency` that doesn't match the sound, notes that are never ended, and notes or a sidechain that `Info` forgot to ask for.

- `@vst.Fuzz(heavy: true)`: the compiler plays a third as much, for a plugin that does more than it has the patience or the memory for. `check` says when you need it.
- `@vst.Fuzz(huge: true)`: the compiler doesn't play it, and the native run does it all. The compiler has 64 MB for everything it copies and patience for some 400,000 simple steps in `new`. A stereo delay of 5 seconds fits, and one of 10 doesn't. Loopers, samplers and long reverbs need this.
- `@vst.Fuzz(loud: true)`: the limit for "blows up" is +160 dB rather than +80, for an equalizer that can stack that much gain.
- `@vst.Fuzz(block_size_matters: true)` waives the block-size fact for a plugin that needs to. A synthesizer usually fails it because a voice didn't start over. When `key.fresh`, restart what belongs to the lane: oscillator, filter. When `key.first`, restart what the eight lanes of a group share: noise, a `dsp.Every`, a `dsp.Smooth`. It ran on, or stood still, while all were silent.

If a plugin traps in a host anyway, the host survives: the plugin passes sound through until restarted, and the reason is printed to stderr. If the framework itself does, the host hears that the call failed, never that it worked.

## Testing your own plugin

```blood
test "12 dB is four times as loud" {
    let r = vst.Rehearsal.new<Gain, Params>(48000.0, 2)
    r.set(Params.Id.Level, 12.0)
    let out = r.play(4800) { frame, channel => 0.1 }
    assert (vst.peak(out[0]) - 0.398).abs() < 0.001
}
```

For a sidechain, `r.play_with_side(4800, { frame, channel => 0.5 }) { frame, channel => 1.0 }`. **The song plays from the start unless you say `r.song_plays(false)`**, at 120 in 4/4. `tempo`, `time_signature(3, 4)`, `song_at(beat)` and `song_loops(from, to)` change that. It also has `press`, `release`, `event`, `bypass`, `watch`, `sent`, `meter`, `keep`, `kept`, `load` (a sound for a slot), `latency` and `tail`, and `Rehearsal.in_blocks` for blocks longer or shorter than 256. `mise run test NAME` runs them.

To listen, there are `vst.peak(xs)`, `vst.loudness(xs)`, `vst.strength(xs, 440.0, rate)` for how much there is of one frequency, and `vst.cents_off(xs, 440.0, rate)` for how far out of tune it is.

## The window

`panel` is a small immediate-mode UI: `draw` runs when something moved, and `ui.knob(rect, Params.Id.Drive)` is a working knob. Lay out by cutting rectangles. A click on the value under a knob or slider lets people type one. Widgets: `knob`, `slider`, `toggle`, `choice` (buttons, or a menu if they don't fit), `menu`, `control` (picks one), `controls` (all of them), `meter`, `curve`, `file`, `presets`, `text`, `card`, `group` (a card with a heading, whose knobs leave the group's name out). Most have a twin ending in `_at` that takes a number, for loops. `mise run look echo out.png` draws the window to a file, after a second of sound that it watched. `mouse=100,40` clicks first, and `mouse=100,40,100,20` drags. `seconds=5` lets a history or a spectrum fill up.

A knob in a group shows the short name if "Bands 2 Threshold" doesn't fit, and then so does the rest of its group. `ui.label(id, "Thresh")` sets another, and `""` none.

Build your own from `ui.canvas`. Between `ui.clip(rect)` and `ui.unclip()` nothing is drawn outside of `rect`. `ui.turn(rect, id)` makes any rectangle behave like a knob, with fine drag, wheel and double click, and `ui.normal(id)` says how far it's turned. `ui.scrolled(rect)` is the wheel on its own. `ui.drag` is for anything else, with a name for each, and `ui.drag_within` for a small handle on a large graph:

```blood
if ui.drag("threshold", graph) is .Some(d) { ui.change(Params.Id.Threshold, d, d.x * 60.0 - 60.0) }
```

The drag also has `d.at`, the place on the panel, and `d.twice` for a double click, and `ui.mouse()` is where the mouse is when nothing is dragged. Whoever asks first gets a press, so for a background with controls on top of it use `ui.drag_behind(name, rect)`: it gets what nothing else took, wherever in `draw` you ask.

`ui.canvas.line`, `path` (through many points), `curve`, `area` (all that is below a curve), `polygon`, `glow` (light that adds up), `disc`, `arc` and the rest are in `mise run api panel`. For what no shape can draw, make the pixels yourself: `ui.canvas.image(rect, pixels, width, height)` stretches them over `rect`, and `ui.canvas.pixels_in(rect)` says how many it has. A shaded scene can be made at half of that and will look fine. `panel.eight_pixels(red, green, blue)` packs what `simd` code worked out. All of it runs on one core, on the thread that the host draws its own windows with, so keep the picture in the panel's struct and make it again only when something in it changed. `mise run speed` says how long a drawing takes while the plugin plays, and `mise run profile NAME window` where that goes.

`ui.params<Params>()` has all the settings as the plugin sees them, and `ui.rate()` the sample rate, so a filter's curve can be drawn with the code that filters.

Whenever a meter changes or `ui.animate()` asks for it, the whole window is drawn again, up to 60 times a second. `ui.redraw_at_most(30)` halves that for a window that is a lot to draw. Pictures that seldom change are best kept in the panel's struct, and drawn with `ui.canvas.image`.

`ui.follow(id, d, d.x)` puts the parameter where the mouse is, along its own curve. One drag may move several parameters, at once or one after the other, as when painting over a row of steps. `ui.set` is for clicks. `ui.play(36, 0.8)` holds a key down for as long as it's called, for hearing a drum by pressing its name.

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

It also has `click`, `double_click`, `wheel`, `write` (types into the value that was clicked), `load` (a file) and `set`, and `w.edits` is what the host heard. `mise run look` shows what it all looks like.

**Another UI than `panel`:** see [docs/systems.md](docs/systems.md#a-ui-of-your-own).

## Tools

`mise tasks` lists them: `new api check test build validate install why params speed profile render listen look`. Parameters are set by name, and the world around the plugin the same way:

```sh
mise run render echo in.wav out.wav "Feedback=80 %"
mise run render my_synth out.wav notes=48,60,64 velocity=0.3 wheel=1 bend=-1 tempo=90 rate=96000
```

`notes=none` holds no keys, for an instrument that plays by itself. `side=kick.wav` goes to the sidechain, `preset="Glass"` starts from a preset, `load=kick.wav` (or `load1=`, for the second slot) picks a file, and `keep=1,0,0.5` or `keep=melody.txt` sets what the plugin keeps. `look` takes all of these too, a sound file included: `mise run look echo in.wav out.png`. `speed` plays noise, and takes the rest, `rate=192000` too, and `mouse=20,30,90,30` for what the window costs while somebody drags.

`"Feedback=0 %@1.5"` moves a knob after 1.5 seconds, and `seconds=8` sets the length. Notes can come from a MIDI file and go to one, so an arpeggiator can play a synth:

```sh
mise run render my_arp silent.wav notes=C2,G2,C3 sent=arp.mid
mise run listen my_synth midi=arp.mid
```

A host that has opened a plugin keeps its code until the host itself ends, so restart the host after you install a new build.

`mise run validator` fetches and builds Steinberg's validator once, for `validate`.

## Examples

`examples/` has small ones that each show one thing, short enough to read in a minute:

| | shows |
|---|---|
| `gain` | the least a plugin needs, and a test |
| `tremolo` | time from the song, a list, presets, lamps in the window |
| `echo` | a delay with a filter in its loop, and a tail |
| `beep` | an instrument, one note at a time |
| `arp` | sending notes on the beat |
| `xy_filter` | a control of your own, and a test of the window |

The tasks take the name of any of them. For a synth with many notes, start with `mise run new my_synth instrument`.

## Where Blood is strict

- `c.tick(c.cords(x))` is refused when both change `c`. Say `let y = c.cords(x)` first.
- The larger of two whole numbers is `std.num.max(a, b)`. Only floats have `a.max(b)`.
- `priv` is for one file. A test in a file of its own sees only what is `pub`, and is told that the rest doesn't exist.
- A type with a range isn't a plain number: `(p.low, 1.0)` is not an `(f32, f32)`, and an `if` can't give one or the other. Read it first: `let low: f32 = p.low`.
- There is no `let line = mut c.lines[i]`. Change `c.lines[i].at` where it is, or pass `mut c.lines[i]` to a function.
- A tuple comes apart, `let (l, r) = pair`, and an array doesn't: use `xs[0]`.

## Limits

- VST3 only, on Linux, macOS and Windows: [docs/systems.md](docs/systems.md). Not yet tried in a real DAW.
- 32-bit audio, mono or stereo, and mono into stereo: the plugin then starts from the same on both sides. At most 512 meters.
- Plugins live in this workspace, and their manifest needs `Dep { name: "vst", allow_ffi: true }`, which `new` writes. Blood doesn't let a downloaded package call C.
- Files are WAV only, picked from a list in the window. They can't be dropped onto it, and a session holds the path, so a moved file has to be picked again.
- `latency` may change with a parameter, and hosts then restart the plugin. They hear of it at once while its window is open, and otherwise the next time they read or set a parameter. The tail may change at any time.
