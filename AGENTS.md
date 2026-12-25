# For agents

Making a plugin takes two reads: `GUIDE.md`, all of it, and then `mise run api dsp`, `mise run api panel` and `mise run api vst`, which list every function with its signature. There is no need to open the sources.

```sh
mise run new my_plugin             # or: mise run new my_synth instrument
mise run check my_plugin           # after every edit: types, and a minute of hard playing
mise run test my_plugin            # its own tests
mise run look my_plugin out.png    # a picture of the window
mise run speed my_plugin           # what it costs
```

- The plugin goes into `plugins/NAME/src/`. `build/` is ignored by git, so it's the place for sounds and pictures.
- `mise run render` writes a file. `mise run listen` plays out loud, so ask first.
- When changing the framework itself, prefer a fact that the compiler works out (`dsp/src/facts.blood`) to a test, and run `mise run test` and `mise run validate`.
