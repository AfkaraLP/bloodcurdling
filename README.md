<div align="center">

# 🩸🧛 B L O O D C U R D L I N G 🧛🩸

</div>

```text
 ▄▄▄▄    ██▓     ▒█████   ▒█████  ▓█████▄
▓█████▄ ▓██▒    ▒██▒  ██▒▒██▒  ██▒▒██▀ ██▌
▒██▒ ▄██▒██░    ▒██░  ██▒▒██░  ██▒░██   █▌
▒██░█▀  ▒██░    ▒██   ██░▒██   ██░░▓█▄   ▌
░▓█  ▀█▓░██████▒░ ████▓▒░░ ████▓▒░░▒████▓
░▒▓███▀▒░ ▒░▓  ░░ ▒░▒░▒░ ░ ▒░▒░▒░  ▒▒▓  ▒
▒░▒   ░ ░ ░ ▒  ░  ░ ▒ ▒░   ░ ▒ ▒░  ░ ▒  ▒
 ░    ░   ░ ░   ░ ░ ░ ▒  ░ ░ ░ ▒   ░ ░  ░
 ░          ░  ░    ░ ░      ░ ░     ░
      ░                            ░
 ▄████▄   █    ██  ██▀███  ▓█████▄  ██▓     ██▓ ███▄    █   ▄████
▒██▀ ▀█   ██  ▓██▒▓██ ▒ ██▒▒██▀ ██▌▓██▒    ▓██▒ ██ ▀█   █  ██▒ ▀█▒
▒▓█    ▄ ▓██  ▒██░▓██ ░▄█ ▒░██   █▌▒██░    ▒██▒▓██  ▀█ ██▒▒██░▄▄▄░
▒▓▓▄ ▄██▒▓▓█  ░██░▒██▀▀█▄  ░▓█▄   ▌▒██░    ░██░▓██▒  ▐▌██▒░▓█  ██▓
▒ ▓███▀ ░▒▒█████▓ ░██▓ ▒██▒░▒████▓ ░██████▒░██░▒██░   ▓██░░▒▓███▀▒
░ ░▒ ▒  ░░▒▓▒ ▒ ▒ ░ ▒▓ ░▒▓░ ▒▒▓  ▒ ░ ▒░▓  ░░▓  ░ ▒░   ▒ ▒  ░▒   ▒
  ░  ▒   ░░▒░ ░ ░   ░▒ ░ ▒░ ░ ▒  ▒ ░ ░ ▒  ░ ▒ ░░ ░░   ░ ▒░  ░   ░
░         ░░░ ░ ░   ░░   ░  ░ ░  ░   ░ ░    ▒ ░   ░   ░ ░ ░ ░   ░
░ ░         ░        ░        ░        ░  ░ ░           ░       ░
░                           ░
```

<div align="center">

### ⚡🎃 VST3 PLUGINS SO TIGHT THEY'LL STOP YOUR HEART 🎃⚡

*A framework for audio effects and instruments, written in [Blood](https://github.com/anomalyco/blood).*<br>
*The compiler PLAYS your plugin before it lets you ship it. It has no mercy. It has no ears either. (See [the fine print](#%EF%B8%8F-the-fine-print-written-in-blood).)*

![type O negative](https://img.shields.io/badge/blood_type-O_negative-8a0303?style=for-the-badge)
![VST3](https://img.shields.io/badge/VST-3-ff0000?style=for-the-badge)
![Linux](https://img.shields.io/badge/linux-x86--64-black?style=for-the-badge&logo=linux&logoColor=white)
![MIT](https://img.shields.io/badge/license-MIT-ff6600?style=for-the-badge)
![garlic free](https://img.shields.io/badge/garlic-free-39ff14?style=for-the-badge)

🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇

**[🔪 START](#-your-first-victim)** ·
**[💉 CODE](#-an-entire-plugin-yes-really)** ·
**[⚰️ THE CRYPT](#%EF%B8%8F-the-crypt-37-plugins-37)** ·
**[📖 THE GUIDE](GUIDE.md)** ·
**[☠️ FINE PRINT](#%EF%B8%8F-the-fine-print-written-in-blood)**

</div>

---

## 📺 ARE **YOU** TIRED OF...

- 😱 plugins that allocate on the audio thread?
- 😱 one NaN eating the whole mix?
- 😱 a synth that sounds different at 64 frames than at 512?
- 😱 parameters that wander out of range at 3 AM?

### 🌟 THEN IT'S TIME TO GET **BLOODCURDLING**! 🌟

| 🩸 | WHAT YOU GET | FOR THE LOW, LOW PRICE OF |
|:-:|---|---|
| 🎛️ | **A parameter is a type.** `f32 where self >= -60.0 && self <= 12.0`. Out of range doesn't compile, or doesn't get in. | one line |
| 🧛 | **The compiler plays your plugin.** If it traps, allocates, makes a NaN or cares how blocks are cut, there is no build. | `@derive(vst.Prove)` |
| 🔬 | **Then it gets tortured natively**, for about a minute of sound: knobs at their extremes, 24 keys at once, blocks from 1 to 4096 frames. | `mise run check` |
| 🪟 | **A window for free**, with a control for every parameter. Draw your own when you feel fancy. | `Face {}` |
| 🎹 | **Voices, MPE, sidechain, presets, tempo, samples in the background**, all handled. | reading [the guide](GUIDE.md) |
| 🚀 | **Eight notes at once with SIMD.** `poly` plays 8 notes with two filters each on **about 0.5 %** of one i5-1135G7 core. | your soul (MIT licensed) |

## 🔪 YOUR FIRST VICTIM

**You will need:** x86-64 Linux, [mise](https://mise.jdx.dev), and the Blood compiler, version 0.0.22:

```sh
curl -fsSLO https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.sh
less install.sh                    # never invite a stranger in without looking
sh install.sh --version 0.0.22
export PATH="$HOME/.blood/bin:$PATH"
```

**Now, at midnight:**

```sh
git clone https://github.com/AfkaraLP/bloodcurdling
cd bloodcurdling
mise trust && mise install

mise run listen beep notes=48,60   # IT'S ALIVE
```

`listen` plays through PipeWire (`pw-play`). No DAW needed. The first run of anything compiles it, so go and light a candle.

**Then raise your own:**

```sh
mise run new tape_echo             # or: mise run new my_synth instrument
mise run check tape_echo           # types, proofs, torture
mise run listen tape_echo song.wav # hear it scream
mise run install tape_echo         # bury it in ~/.vst3
```

It all lives in `plugins/tape_echo/src/tape_echo.blood`. One file. One coffin.

## 💉 AN ENTIRE PLUGIN (YES, REALLY)

```blood
// The range is the type. Nothing can put a value outside it.
pub type Level = f32 where self >= -60.0 && self <= 12.0

@derive(Copy, vst.Params)
pub struct Params {
    @vst.Params(default: "0 dB")
    level: Level
}

@derive(vst.Prove)   // 🧛 "I vant to play your plugin"
pub struct Gain { params: Params }

impl vst.Plugin<Params> for Gain {
    fn info() -> vst.Info { vst.Info { name: "Gain", vendor: "Examples" } }
    fn new(setup: vst.Setup, params: Params) -> Self { Gain { params } }
    fn process(mut plugin: Self, mut io: vst.Block) {
        let g = dsp.gain(plugin.params.level)
        io.map { _, x => x * g }
    }
}

/// No `draw`, so the window is a knob for every parameter.
@derive(Copy)
pub struct Face {}
impl panel.Panel for Face { fn new() -> Self { Face {} } }
```

That's [`examples/gain`](examples/gain/src/gain.blood). It even has a test.

## ⚰️ THE CRYPT: 37 PLUGINS! *37!!*

*Family portraits, taken by `mise run look` (they do show up in photographs):*

| | |
|:-:|:-:|
| ![Golem's window](docs/golem.png) | ![Prism's window](docs/prism.png) |
| `golem` | `prism` |
| ![Clave's window](docs/clave.png) | ![Kit's window](docs/kit.png) |
| `clave` | `kit` |

### 🍼 Baby bats: [`examples/`](examples)

Small, and each shows one thing. **Start here.**

| | |
|---|---|
| 🔊 [`gain`](examples/gain/src/gain.blood) | the least a plugin needs |
| 〰️ [`tremolo`](examples/tremolo/src/tremolo.blood) | wobbles in time with the song |
| 🗣️ [`echo`](examples/echo/src/echo.blood) | echo... *echo...* each one darker than the last |
| 📟 [`beep`](examples/beep/src/beep.blood) | an instrument, one note at a time |
| 🪜 [`arp`](examples/arp/src/arp.blood) | sends notes on the beat |
| 🎯 [`xy_filter`](examples/xy_filter/src/xy_filter.blood) | drag a dot, feel powerful |

### 🧟 Full-grown monsters: [`plugins/`](plugins)

<details open>
<summary><b>🎹 INSTRUMENTS OF TORTURE</b> (10)</summary>

| | |
|---|---|
| `fm_keys` | four sine waves that bend each other |
| `golem` | wavetables, unison, and four routes from anything to anything |
| `kit` | six drums made from scratch, and a sixteen-step pattern |
| `mallet` | things to hit |
| `pocket` | a sampler: your sound file, up and down the keyboard |
| `poly` | two oscillators, a filter, sixteen notes, MPE |
| `prism` | wavetables from your own WAV files |
| `scribble` | a synthesizer whose wave you draw |
| `undertow` | a bass for one finger |
| `wire` | plucked and bowed strings |

</details>

<details>
<summary><b>🌫️ ECHOES FROM BEYOND</b> (9): reverbs, delays and things that won't stay dead</summary>

| | |
|---|---|
| `chapel` | convolution reverb: bring a recording of a room, or have one made |
| `glacier` | shimmer reverb with a freeze |
| `hollow` | a convolution reverb that makes its own rooms |
| `loom` | a cloud of up to 24 grains |
| `parrot` | a vocoder |
| `retrace` | repeats, reverses, slows or stops what just happened |
| `revenant` | stops a moment of sound and *keeps it* |
| `scatter` | cuts the song into steps and does terrible things to each |
| `wow_echo` | a tape delay with a wobble |

</details>

<details>
<summary><b>🪓 BLUNT AND SHARP OBJECTS</b> (6): dynamics, EQ, dirt</summary>

| | |
|---|---|
| `carve` | steps back only at the frequencies where the sidechain is loud |
| `contour` | six-band dynamic equalizer |
| `drive` | warm to filthy |
| `duck` | a sidechain compressor that sees the kick coming |
| `hush` | learns a noise, then silences it. Forever. |
| `strata` | three-band compressor and drive, into a limiter |

</details>

<details>
<summary><b>🔮 PUPPET MASTERS</b> (6): they make no sound, they make <i>others</i> do it</summary>

| | |
|---|---|
| `chord` | one finger, whole chord. Its window is plain X11, no `panel` |
| `clave` | rhythms on six rings |
| `envoy` | a melody you draw, with chance and ratchets |
| `orbit` | four rings of steps, each with its own length and speed |
| `ripple` | echoes for notes instead of sound |
| `strider` | walks through the chord you hold |

</details>

## 🕯️ SPELLS

```sh
mise run render drive in.wav out.wav "Drive=24 dB"         # curse a sound file
mise run listen poly notes=48,60,64                        # summon a chord
mise run look golem golem.png                              # photograph the beast
mise run speed poly                                        # take its pulse
mise run profile poly                                      # perform the autopsy
mise run why drive                                         # ask the dead what killed them
mise run params drive                                      # list its organs
mise run api Note                                          # consult the grimoire
```

`mise tasks` lists the rest. Everything else, from presets to proofs to windows, is in **[📖 GUIDE.md](GUIDE.md)**, which is written by someone with much better taste.

## ☠️ THE FINE PRINT (WRITTEN IN BLOOD)

Even vampires have to be honest in a README:

- 🐧 **Linux x86-64 and VST3 only.** 32-bit audio, mono or stereo.
- 🧪 **Not yet tried in a real DAW.** Be the first one into the haunted house, and please tell us what you find.
- 🔍 **The playing is evidence, not a proof for every sound.** What the types and effects say (no I/O, no locks, no parameter out of range) holds for every input. A trap that needs a rare combination can still slip through.
- 👂 **Nothing here knows what sounds good.** Clicks and wrong pitches pass every check, so listen.
- 🚢 **Ship with `mise run build` or `mise run install`.** Plain `blood build` skips the long native run.
- 🏚️ **Your plugins live in this workspace,** beside the others.
- 📁 **WAV files only,** and a session remembers the path rather than the sound.

## 📜 LAST WILL AND TESTAMENT

[MIT](LICENSE). The font in the windows comes with [its own license](panel/OFL.txt).

<div align="center">

🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇

### 🧛 *THANK YOU FOR BLEEDING WITH US* 🧛

**⭐ Smash that star or be haunted by a 50 Hz hum for seven years ⭐**

<sub>No plugins were harmed in the making of this framework. Several were refused by the compiler.</sub>

</div>
