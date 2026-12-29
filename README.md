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

### ⚡🎃 VST3 AND CLAP PLUGINS SO TIGHT THEY'LL STOP YOUR HEART 🎃⚡

*A framework for audio effects and instruments, written in [Blood](https://github.com/anomalyco/blood).*<br>
*The compiler PLAYS your plugin before it lets you ship it. It has no mercy. It has no ears either. (See [the fine print](#%EF%B8%8F-the-fine-print-written-in-blood).)*

![type O negative](https://img.shields.io/badge/blood_type-O_negative-8a0303?style=for-the-badge)
![VST3](https://img.shields.io/badge/VST-3-ff0000?style=for-the-badge)
![CLAP](https://img.shields.io/badge/CLAP-1.2-ff0000?style=for-the-badge)
![Linux](https://img.shields.io/badge/linux-x86--64-black?style=for-the-badge&logo=linux&logoColor=white)
![macOS](https://img.shields.io/badge/macOS-apple_silicon-black?style=for-the-badge&logo=apple&logoColor=white)
![Windows](https://img.shields.io/badge/windows-x86--64-black?style=for-the-badge)
![MIT](https://img.shields.io/badge/license-MIT-ff6600?style=for-the-badge)
![garlic free](https://img.shields.io/badge/garlic-free-39ff14?style=for-the-badge)

🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇 🩸 🦇

**[🔪 START](#-your-first-victim)** ·
**[💉 CODE](#-an-entire-plugin-yes-really)** ·
**[⚰️ THE CRYPT](#%EF%B8%8F-the-crypt-6-plugins-6)** ·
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
| 🧛 | **The compiler plays your plugin.** If it traps, allocates, makes a NaN or cares how blocks are cut, there is no build. | `@derive(vst.Fuzz)` |
| 🔬 | **Then it gets tortured natively**, for about a minute of sound: knobs at their extremes, 24 keys at once, blocks from 1 to 4096 frames. | `mise run check` |
| 🪟 | **A window for free**, with a control for every parameter. Draw your own when you feel fancy. | `Face {}` |
| 🔮 | **Or let the graphics card draw it**, on all three systems. The same `draw`, a millisecond a frame at any size, and shaders that are structs. | `mise run new hex effect gpu` |
| 🧟 | **Two bodies, one soul.** Every build is a VST3 plugin and a CLAP one, with the same sound and the same sessions. | nothing at all |
| 🎹 | **Voices, MPE, sidechain, presets, tempo, samples in the background**, all handled. | reading [the guide](GUIDE.md) |
| 🚀 | **Eight notes at once with SIMD.** The synth that `mise run new` digs up plays 8 notes on **about 0.2 %** of one i5-1135G7 core. | your soul (MIT licensed) |

## 🔪 YOUR FIRST VICTIM

**You will need** a haunted house, [mise](https://mise.jdx.dev), and the Blood compiler, version 0.0.25. Three kinds of house will do:

- 🐧 **Linux**, x86-64. Nothing else.
- 🍎 **macOS 15 or newer**, Apple silicon. And Xcode's command line tools: `xcode-select --install`
- 🪟 **Windows 10 or newer**, x86-64. And [Visual Studio's C++ build tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the Windows SDK, Git and PowerShell 7

On Linux and macOS, summon the compiler like this:

```sh
curl -fsSLO https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.sh
less install.sh                    # never invite a stranger in without looking
sh install.sh --version 0.0.25
export PATH="$HOME/.blood/bin:$PATH"
```

On Windows, like this, in PowerShell 7:

```powershell
irm https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.ps1 -OutFile install.ps1
Get-Content install.ps1            # strangers knock here too
pwsh -File install.ps1 -Version 0.0.25
$env:PATH = "$env:LOCALAPPDATA\Programs\Blood\bin;$env:PATH"
```

**Now, at midnight:**

```sh
git clone https://github.com/AfkaraLP/bloodcurdling
cd bloodcurdling
mise trust && mise install

mise run listen beep notes=48,60   # IT'S ALIVE
```

No DAW needed: `listen` plays through whatever your system has (on Linux, PipeWire's `pw-play`). The first run of anything compiles it, so go and light a candle.

**Then raise your own:**

```sh
mise run new tape_echo             # or: mise run new my_synth instrument
mise run check tape_echo           # types, fuzzing, torture, tests, a portrait
mise run listen tape_echo song.wav # hear it scream
mise run install tape_echo         # bury it where hosts dig
mise run export tape_echo          # one coffin for Linux, macOS and Windows, nailed shut on any of them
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

@derive(vst.Fuzz)   // 🧛 "I vant to play your plugin"
pub struct Gain { params: Params, gains: [dsp.Smooth; 2] }

impl vst.Plugin<Params> for Gain {
    fn info() -> vst.Info { vst.Info { name: "Gain", vendor: "Examples" } }
    fn new(setup: vst.Setup, params: Params) -> Self {
        let gain = dsp.Smooth.new(setup.rate, 0.01, dsp.gain(params.level))
        Gain { params, gains: [gain, gain] }
    }
    fn process(mut plugin: Self, mut io: vst.Block) {
        let g = dsp.gain(plugin.params.level)
        io.map { channel, x => x * plugin.gains[channel].next(g) }   // glides, so no clicks
    }
}

/// No `draw`, so the window is a knob for every parameter.
@derive(Copy)
pub struct Face {}
impl panel.Panel for Face { fn new() -> Self { Face {} } }
```

That's [`examples/gain`](examples/gain/src/gain.blood). It even has a test.

## ⚰️ THE CRYPT: 15 PLUGINS! *15!!*

*Family portraits, taken by `mise run look` (they do show up in photographs):*

| | |
|:-:|:-:|
| ![Catgut's window](docs/catgut.png) | ![Grand Guignol's window](docs/guignol.png) |
| `catgut` | `guignol` |
| ![Sanguine 50's window](docs/sanguine.png) | ![Mausoleum's window](docs/mausoleum.png) |
| `sanguine` | `mausoleum` |
| ![Autopsy's window](docs/autopsy.png) | ![Bonebox's window](docs/bonebox.png) |
| `autopsy` | `bonebox` |
| ![Tetrad's window](docs/tetrad.png) | ![Rime's window](docs/rime.png) |
| `tetrad` | `rime` |
| ![Gain's window](docs/gain.png) | ![Beep's window](docs/beep.png) |
| `gain` | `beep` |
| ![Tremolo's window](docs/tremolo.png) | ![Echo's window](docs/echo.png) |
| `tremolo` | `echo` |
| ![Arp's window](docs/arp.png) | ![XY Filter's window](docs/xy_filter.png) |
| `arp` | `xy_filter` |
| ![Ectoplasm's window](docs/ectoplasm.png) | |
| `ectoplasm`, seen by a graphics card | |

### 🍼 Baby bats

Small, and each shows one thing. **Start here.**

| | |
|---|---|
| 🔊 [`gain`](examples/gain/src/gain.blood) | the least a plugin needs |
| 〰️ [`tremolo`](examples/tremolo/src/tremolo.blood) | wobbles in time with the song |
| 🗣️ [`echo`](examples/echo/src/echo.blood) | echo... *echo...* each one darker than the last |
| 📟 [`beep`](examples/beep/src/beep.blood) | an instrument, one note at a time |
| 🪜 [`arp`](examples/arp/src/arp.blood) | sends notes on the beat |
| 🎯 [`xy_filter`](examples/xy_filter/src/xy_filter.blood) | drag a dot, feel powerful |

### 🧛 Elder vampires

Whole plugins, each raised from the grave by an AI in one night (well, half an hour). **Steal from their coffins.**

| | |
|---|---|
| 🎸 [`catgut`](examples/catgut/src/catgut.blood) | eight electric guitars, two basses, an acoustic and a ukulele, made of nothing but physics and held against recordings of real ones, with hands, pedals, amps and squeaky fingers |
| 🎹 [`guignol`](examples/guignol/src/guignol.blood) | eight pianos, 88 keys of strings, felt, wood and iron each, one of them copied key by key from a real baby grand, and a ninth that you sew together yourself |
| 🩸 [`sanguine`](examples/sanguine/src/sanguine.blood) | a tube amp that sags, glows and lets you drag the microphone, every pixel painted by hand |
| 🔪 [`autopsy`](examples/autopsy/src/autopsy.blood) | a sampler: cut a WAV open and lay its pieces out on the keys |
| 🥁 [`bonebox`](examples/bonebox/src/bonebox.blood) | eight drums made from nothing, and a grid to paint them on |
| 🪦 [`mausoleum`](examples/mausoleum/src/mausoleum.blood) | a reverb of up to ten seconds, as a waterfall to turn around |
| 🕸️ [`tetrad`](examples/tetrad/src/tetrad.blood) | an FM synth whose four operators bite each other |
| 👻 [`ectoplasm`](examples/ectoplasm/src/face.blood) | a chorus of voices that aren't there, and a window that is one shader: **your graphics card is now haunted** |
| ❄️ [`rime`](examples/rime/src/rime.blood) | paint frost on a spectrogram, and what's under it freezes |

Want something polyphonic? `mise run new my_synth instrument` digs up a synth with sixteen notes, ready to be ruined by you.

## 🕯️ SPELLS

```sh
mise run render echo in.wav out.wav "Feedback=80 %"       # curse a sound file
mise run listen beep notes=48,60,64                        # summon a chord
mise run render beep "Release=*" notes=C2:1,C3v0.3:2       # line up the suspects
mise run render beep b.wav notes=C3:2 like=real.wav "Release=10 ms..2 s" # clone a voice from beyond
mise run look tremolo bat.png                              # photograph the beast
mise run speed beep                                        # take its pulse
mise run profile beep                                      # perform the autopsy
mise run why gain                                          # ask the dead what killed them
mise run test gain twice as loud                            # interrogate one witness
mise run params echo                                       # list its organs
mise run api Note                                          # consult the grimoire
```

`mise tasks` lists the rest. Everything else, from presets to fuzzing to windows, is in **[📖 GUIDE.md](GUIDE.md)**, which is written by someone with much better taste.

## ☠️ THE FINE PRINT (WRITTEN IN BLOOD)

Even vampires have to be honest in a README:

- 🏠 **VST3 and CLAP, and nothing else.** 32-bit audio, mono or stereo. No Intel Macs.
- 🪟 **Blood itself calls its Windows support experimental.** All our plugins pass the same checks there as anywhere, but now you know.
- 🍎 **Macs fear strangers.** A plugin somebody downloads needs Apple's blessing first: your own certificate, and notarization.
- 🧪 **Hardly tried in real DAWs.** REAPER on Linux plays both kinds, and they sound the same there to the last bit. The other houses are still haunted: go in, and please tell us what you find.
- 🔍 **The playing is evidence, not a proof for every sound.** What the types and effects say (no I/O, no locks, no parameter out of range) holds for every input. A trap that needs a rare combination can still slip through.
- 👂 **Nothing here knows what sounds good.** Clicks (`dsp.Smooth` your knobs!) and wrong pitches pass every check, so listen.
- 🚢 **Ship with `mise run build` or `mise run install`.** Plain `blood build` skips the long native run, and brands the plugin for it: hosts show "Gain (not fully checked)".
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
