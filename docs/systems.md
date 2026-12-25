# Systems

The source is the same everywhere, and so are the commands. What differs:

| | Linux | macOS | Windows |
|---|---|---|---|
| runs on | x86-64 | Apple silicon, macOS 15 | x86-64, Windows 10 |
| besides [mise](https://mise.jdx.dev) and Blood | nothing | Xcode's command line tools: `xcode-select --install` | Visual Studio's C++ build tools, with the Windows SDK |
| `install` puts it in | `~/.vst3` | `~/Library/Audio/Plug-Ins/VST3` | `%LOCALAPPDATA%\Programs\Common\VST3` |
| sizes in `vst.Ask` are in | pixels | points | pixels |
| `why` and `profile` point at | a line | a line | the function it is in, as Blood notes no lines there. A trap in your own code still has its line |

Build on the system you build for. A Mac refuses a downloaded plugin that Apple hasn't seen: to give yours to others, sign it with your own certificate and have it notarized. Blood calls its Windows support experimental.

`.github/workflows/ci.yml` tries the framework, the examples and what `new` makes on all three, and keeps pictures of their windows.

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
