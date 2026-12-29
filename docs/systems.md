# Systems

The source is the same everywhere, and so are the commands. What differs:

| | Linux | macOS | Windows |
|---|---|---|---|
| runs on | x86-64 | Apple silicon, macOS 15 | x86-64, Windows 10 |
| besides [mise](https://mise.jdx.dev) and Blood | nothing | Xcode's command line tools: `xcode-select --install` | Visual Studio's C++ build tools, with the Windows SDK |
| `install` puts it in | `~/.vst3` and `~/.clap` | `VST3` and `CLAP` in `~/Library/Audio/Plug-Ins` | `VST3` and `CLAP` in `%LOCALAPPDATA%\Programs\Common` |
| sizes in `vst.Ask` are in | pixels | points | pixels |
| `why` and `profile` point at | a line | a line | the function it is in, as Blood notes no lines there. A trap in your own code still has its line |

A Mac refuses a downloaded plugin that Apple hasn't seen: to give yours to others, sign it with your own certificate and have it notarized. Blood calls its Windows support experimental.

## VST3 and CLAP

`build`, `install` and `export` make both, out of the same library: only its place and its name differ. A session that one of them saved opens in the other. What a host can do differs a little:

| | VST3 | CLAP |
|---|---|---|
| known by | `Info.id`, or else its vendor and name | the same. Without an `id` it's `vendor.name`, in small letters |
| `Info.category` | as it is | in CLAP's words, for those that have one |
| presets | a parameter called Preset | in the host's own browser, if it has one for CLAP. REAPER 7.86 doesn't show them |
| modulation | none | moves any parameter without a step, and leaves it where it was in the window and in the song |
| bends and pressure of single notes | note expression and MPE | note expression |
| on Linux | a bundle | a file. One that draws with the graphics card gets a folder, as wgpu is beside it |

Not there in CLAP: parameters for single notes (`Event.NoteBend` and `NotePressure` are), windows that float by themselves, and 64-bit audio.

`mise run validate` tries both with their own validators, and with two small hosts of ours, `scripts/host.py` and `scripts/clap.py`. The second one also expects the CLAP plugin to sound like the VST3 one. clap-validator may warn about denormals for a plugin that does next to nothing: it measures how long it takes to make them itself, and `clap.py` measures only the plugin.

## For all three from one

```sh
mise run export tape_echo         # build/export/TapeEcho.vst3, and build/export/clap/SYSTEM/TapeEcho.clap
```

For VST3 that is one bundle with a program for each system, and it works on all of them. CLAP has no such bundles, so there it's one for each. It takes no Mac, no Windows and none of their SDKs: `tool/cross/` lists what a plugin calls there, and the real libraries are found where it's played.

- The long native run is done on your system. The other two are the same code, and what the compiler proves is proven for them too, but nobody has played them until you do.
- If a plugin calls something of the system that isn't in the list, the message says what to add where.
- C of your own can't include the system's headers, as there are none for the other systems.
- For Macs it's still unsigned, or rather signed by nobody. Signing and notarizing take an Apple account, and tools like `rcodesign` do it from any system.

`.github/workflows/ci.yml` tries the framework and two plugins on all three, and compiles every example. `full.yml` tries every example, what `new` makes and what `export` makes on all three. It runs by itself when the compiler or the export changes, and otherwise with `gh workflow run full`. Both keep pictures of the windows.

## On the graphics card

`mise run new NAME effect gpu` does this by itself. For a plugin that is there already:

1. `Dep { name: "gpu", allow_ffi: true }` in its `package.blood`.
2. In `entry.blood`, `provide { surface.System, gpu.Wgpu } { gpu.answer<Face>(ask) }` in place of what is there for `panel.answer`. And in its `main`, for `mise run look`, `provide { std.Unsafe } { provide { gpu.Wgpu } { studio.run_with<Echo, Params, Face>({ c => gpu.picture(c) }) } }` in place of `studio.run<Echo, Params, Face>()`.
3. In a panel that reads or writes `ui.canvas.pixels`: there are none on a graphics card. `ui.canvas.image` draws a picture of your own, and `ui.canvas.paste` a whole canvas that you kept.

It goes through [wgpu](https://github.com/gfx-rs/wgpu-native): Metal on a Mac, Direct3D 12 or Vulkan on Windows, Vulkan on Linux. Its library, 7 to 9 MB, is fetched once and lies in the bundle beside the plugin. Opening the window takes up to a tenth of a second longer.

`mise run look` and `check` have the graphics card draw the picture too, without a window, and say what it has against a shader.

Where there is no graphics card, or it stops answering, the processor draws the window without its shaders, which could take it seconds. Standard error says why, and `gpu.paints(ui)` is false, for drawing something simpler. `BLOOD_GPU=off` in the environment asks for that, `BLOOD_GPU=say` has it say which card draws, and a path there is another library to use.

## A UI of your own

`panel` can be left out. Answer `call.editor()` in `entry.blood` yourself. It asks five things (`Size`, `Open`, `Tick`, `Resize`, `Close`) and gives you the host's window and a `vst.Link` to the parameters.

`surface.Surface` goes from there to pixels on every system. It sits in the host's window, tells what the mouse and the keyboard do, and shows a picture you made:

```blood
while w.surface.next() is .Some(event) {
    if event is .Press { x, .. } { w.pick(x) }
}
w.surface.show(picture(w.surface.width(), w.surface.height()))
```

`panel` itself is made that way, in `panel/src/window.blood`. A toolkit with windows of its own takes `parent` instead, which is an X11 window, an `HWND` or an `NSView`. There is one source for all systems, so guard what only one of them has with `if std.os.target() is .Windows { .. }` and `@target(os: "windows")` on the C function.
