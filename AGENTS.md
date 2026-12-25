# For agents

Making a plugin takes two reads: `GUIDE.md`, all of it, and then `mise run api dsp`, `mise run api panel` and `mise run api vst`, which list every function with its signature. There is no need to open the sources.

Then `mise run new my_plugin` (or `new my_synth instrument`), `check` after every edit, and `test`, `look my_plugin build/out.png` and `speed` when it plays.

- The plugin goes into `plugins/NAME/src/`. `build/` is ignored by git, so it's the place for sounds and pictures.
- `mise run render` writes a file. `mise run listen` plays out loud, so ask first.
- When changing the framework itself, prefer a fact that the compiler works out (`dsp/src/facts.blood`) to a test, and run `mise run test` and `mise run validate`.
