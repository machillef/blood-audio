# blood-audio

Headless audio authoring in [Blood](https://github.com/anomalyco/blood) for agents. The same 20 commands work from the **command line** and over **MCP**. Build effects, layer recordings, arrange music, simulate a mix and export it for an application, film or game. No audio device or hosted generation service is required.

> Personal experiment — no support or maintenance commitment; external PRs and issues are disabled.

![The theme of the showcase: wave, loop seam and spectrogram](docs/renders/theme.png)

An agent cannot hear, so it gets the sound as a picture and as numbers. This is an 8-bar loop, and next to its wave are the 10 ms around the point where it repeats. Listen to it: [`theme.wav`](docs/renders/theme.wav).

![Five variations of a footstep](docs/renders/step.png)

One recipe, five footsteps ([1](docs/renders/step.1.wav), [2](docs/renders/step.2.wav), [3](docs/renders/step.3.wav), [4](docs/renders/step.4.wav), [5](docs/renders/step.5.wav)). Also in the showcase: [blade hit](docs/renders/blade_hit.1.wav), [laser bolt](docs/renders/bolt.1.wav), [coin](docs/renders/coin.1.wav), [interface chime](docs/renders/ui_confirm.wav) and [treasure chest](docs/renders/chest_open.wav).

<details><summary>A file with faults, and the whole showcase</summary>

![A clipped sine that was cut in the middle of a wave](docs/renders/broken-loop.png)

![All 16 clips of the showcase](docs/renders/overview.png)
</details>

## Build

Linux, Blood 0.0.23 and clang. Only Opus export needs FFmpeg with libopus. The Python 3 tests detect Node, Chrome or Chromium and FFmpeg, and report missing optional tools as skips. `BLOOD_AUDIO_CHROME` can point to a browser executable.

```bash
tools/build.sh          # build/blood-audio, one program without libraries of its own
tools/build.sh check    # type check
tools/build.sh test     # unit tests
python3 -m unittest discover -s tests     # the built program from outside
python3 tools/bench.py  # the measurements below
```

- The first build fetches Blood's own `audio` and `image` packages.
- GitHub runs all of these except the measurements on every pull request.
- `BLOOD_ENV=file` names a shell file that puts Blood and its C compiler in the environment. `BLOOD_MEMORY` changes the 6 GB cap on the compiler.

## Use

```bash
blood-audio guide                                 # every voice with its fields, and an example
blood-audio open game.json --new
blood-audio edit game.json --changes '{"do":"sound","id":"pickup","layers":[{"voice":"chime","hz":"E6","ms":260}]}'
blood-audio visualize game.json --id pickup       # game-pickup.png
blood-audio validate game.json --strict
blood-audio render game.json --out sounds --stems
blood-audio qa any.wav --loop --lufs -16
blood-audio COMMAND --help                        # every argument
```

As an MCP server, for any client that takes this form:

```json
{ "mcpServers": { "blood-audio": { "command": "/path/to/build/blood-audio", "args": ["mcp"] } } }
```

- **One core.** Both doors read the same command table and call the same function. The tests make the same calls through both and compare answers, projects, `.wav` files and pictures byte for byte.
- **Sounds** combine 20 synth voices and a WAV sample voice. Use up to 32 takes. `preset` lists 36 editable recipes including notifications, weather, wildlife, machinery and foley.
- **Music** uses scale degrees, reusable step patterns, progressions and named sections with tempo and dynamics. Whole-piece loops fold the ring-out into the start.
- **Edits are all or nothing.** `edit` takes a list of changes, renders what changed, and answers with the problems that appeared, the ones that went away and how the loudness moved.
- **`validate` and `qa`** find silence, dead channels, clipping, true peaks over the limit, clicks, loop seams, wrong loudness, late starts, cut-off ends, mud, harshness, and channels that cancel out. They also take any `.wav`.
- **`render`** gives the same bytes for the same file. `--stems` writes the layers or instrument groups as well.
- **`export`** writes WAV or Ogg Opus files, `manifest.json` and `blood-audio.js`, a WebAudio player without dependencies.
- **`play`** hands the sound to `pw-play`, `paplay` or `aplay`, and says so when there is none.

[`docs/SKILL.md`](docs/SKILL.md) is a skill for agents. Copy it to `.claude/skills/blood-audio/SKILL.md` in a project that uses the program, or to where your agent looks for skills.

In a web page:

```js
import { loadBank } from "./audio/blood-audio.js";
const bank = await loadBank("./audio/");
button.onclick = async () => { await bank.resume(); bank.play("step"); bank.music("theme"); };
```

With multiple takes, automatic playback avoids consecutive repeats of a take index. The seed defaults to 1.

## Agent workflows

```bash
blood-audio schema > project.schema.json
blood-audio schema --changes > changes.schema.json
blood-audio preset
blood-audio preset game.json --type machine.servo --size small --variations 4
blood-audio audit game.json --cache build/cache --strict
blood-audio compare game.json --id machine_servo --second machine_servo --take 2
blood-audio similarity game.json --threshold 0.95
blood-audio budget game.json --bits 24
blood-audio fix game.json --dry
```

`schema` describes the JSON structure. `open` checks additional rules such as valid references, pattern lengths and bar ranges. The current project version is 1. Reading an unversioned file is supported; `migrate` or the next successful edit writes version 1. Keep version control for rollback. Unknown versions fail. MCP returns `structuredContent` alongside text and optional image blocks.

`--strict` makes a QA error fail the command with `qa_failed` before writing deliverables. A cache may still be populated. Without it, read `passed` even on exit 0. Only warnings can go in `allow`. `fix` suggests edits and previews the affected clips. Pass `--dry false` explicitly to apply supported changes (duplicate takes, empty tails, peak targets and delayed layers); inspect remaining findings. For other problems use `edit`. An explicit `--cache DIR` shares unquantized float WAVs across commands. Keys include version, recipe, take and recorded sample content. Keep this directory local and trusted; clearing it costs a rerender. The renderer batches jobs, but still holds finished clips in memory.

`budget` reports WAV bytes and decoded float PCM bytes at 48 kHz, excluding player, metadata and browser overhead. `audit` adds clip QA and pair screening. `similarity` compares duration, loudness and four RMS bands. Up to 200 pairs are returned. A high score suggests review; only `identical` means the rendered samples match. `compare` reports second minus first; it also accepts `compare a.wav --other b.wav`.

### Recordings and effects

Use an authorized local recording relative to the project. The sample is resampled at render time. Avoid changing sources during a render. This example mixes a recording with a synthetic layer:

```json
{"do":"sound","id":"latch","layers":[
  {"voice":"sample","file":"takes/latch.wav","rate":0.94,"fx":{"highpass":80,"eq_hz":1200,"eq_db":2}},
  {"voice":"strike","material":"metal","hz":370,"gain":-9,"fx":{"space":"room","wet":0.16}}
]}
```

`guide` gives all field ranges. The optional `fx` object on a layer handles ADSR (ms, sustain 0–1), pitch and gain ramps, an LFO in Hz, tremolo, vibrato, filter sweeps, EQ, tape drive, distortion, chorus, delay and room, hall, outside or cave reflections. Use `tail` in ms for effect decay. The main sound's explicit `seconds` still caps the whole result.

### Timed audio and adaptive music

[`transit.json`](examples/transit.json) is a station soundscape with three takes of a gate, an alert, an analog pad and two synchronized music layers. Each beat has three steps. The middle section changes tempo. `progression` repeats scale degrees across bars for tracks with `follow: true`. A track takes either `steps` or `sequence`, an ordered list of names from the piece's `patterns`.

```bash
blood-audio mix examples/transit.json --scenario @examples/transit-events.json --out build/transit.wav --strict
blood-audio export examples/transit.json --out build/transit --codec opus --strict
```

Events are ordered by `at` in milliseconds. Optional `ms` trims or repeats a looping source. Set `gain` in dB, `pan`, `distance` and `variation`. `mix` cycles takes by default. `--buses '[{"id":"music","gain":-4},{"id":"movement","mute":true}]'` adjusts groups. `--limit` caps simultaneous cues including music. `pre`, `post`, `first_over_ms`, `peak_voices`, `dropped` and `risks` describe the mix. A masking risk is a difference of 10 dB or more in overlapping clips' whole-clip mid-band levels. It is a heuristic, not an audibility test. `--master false` disables compression and limiting. Inspect `pre` for overloads: unprotected WAV output can clip.

```js
const bank = await loadBank("./transit/", { preload: ["ui", "music"], seed: 17 });
await bank.load(["movement", "ambience"]);
await bank.resume(); // within a user gesture for a live AudioContext
bank.music(["night", "motion"], { levels: { motion: 0 }, loopFrom: "travel", loopTo: "arrival" });
bank.layer("motion", 0.7, { sync: "beat", fade: 0.2 });
bank.play("gate", { position: [1, 0, -2] });
bank.volume("movement", 0.8);
bank.play("alert"); // ducks the music
// Later, schedule the outro:
bank.music("night", { section: "arrival", sync: "bar", loop: false });
```

Use equal durations and section maps for simultaneous layers. `loopTo` is exclusive. Check interior region seams separately; automatic seam QA covers whole loops. Load by ID or bus before playback (`preload: false` defers everything). `play` returns `null` when suppressed. Custom buses feed `sfx`; `sfx` and `music` feed `master`. `volume` uses linear gain and `mute` toggles a bus. Set `cooldown` (ms), `polyphony`, `priority` and music `duck` (dB) per sound. The browser caps effects separately from music, uses seeded take selection, spatial panning and WebAudio dynamics. Offline mix uses Blood DSP; it does not emulate a browser sample for sample.

Opus export verifies duration and checks each decoded file including loop joins before strict delivery. Use a browser with Ogg Opus decoding. Choose WAV for lossless output. A consumer such as `blood-3d` can read the version 1 manifest without loading the JS player.

## Showcase

[`examples/lantern-hollow/changes.json`](examples/lantern-hollow/changes.json) holds the whole recipe, and [`lantern-hollow.json`](examples/lantern-hollow/lantern-hollow.json) is the project it makes:

```bash
blood-audio open hollow.json --new --name "Lantern Hollow"
blood-audio edit hollow.json --changes @examples/lantern-hollow/changes.json
blood-audio render hollow.json --out sounds
```

A test renders it again and compares every file in `docs/renders` with the result.

## Usage log

Each command adds one line to `$XDG_STATE_HOME/blood-audio/usage.jsonl` (by default `~/.local/state/blood-audio/usage.jsonl`), so that `blood-audio usage --days 7` can tell how agents use the program and which errors they meet. Nothing is sent anywhere.

```json
{"ts":1790000000000,"tool":"blood-audio","surface":"mcp","cmd":"render","ms":240,"ok":false,"err":"no_file"}
```

- That is all it holds: no arguments, paths, names or messages. A command that does not exist is logged as `unknown`.
- `BLOOD_AUDIO_NO_LOG=1` turns it off. `BLOOD_AUDIO_LOG_FILE=path` moves it.
- The folder is made with mode 0700 and the file with 0600. A log that cannot be written never fails a command.

## Speed

Measured with `tools/bench.py` on an Intel Core i5-10500T, with the showcase. Each command is a whole process, unless the row says otherwise.

| What | Median |
|---|---|
| Program | 1.9 MB |
| `validate`, one footstep with 5 takes | 24 ms, 16 MB peak |
| `validate`, one laser bolt with 3 takes | 88 ms, 16 MB peak |
| `render`, the 8-bar theme (15.2 s, 8 tracks) | 2224 ms, 23 MB peak |
| `render`, the whole project (16 files) | 2355 ms, 48 MB peak |
| `qa`, the theme as a .wav | 188 ms, 18 MB peak |
| `visualize`, the footsteps | 322 ms, 16 MB peak |
| `visualize`, the theme | 2430 ms, 23 MB peak |
| `export`, the whole project | 2328 ms, 48 MB peak |
| `edit` of a footstep in a running MCP session, 5 takes before and after | 22 ms |

Clips are rendered on all cores, one clip on one core, so the theme takes most of the time of the whole project.

## Limits

- Checks measure, they do not listen. A file that passes is technically clean, and may still sound dull or wrong.
- Render at 48 kHz, 16 or 24 bits for WAV. Sample layers read mono/stereo WAV, with up to 60 seconds per layer. Opus is export-only. Reproducibility for Opus also requires the same FFmpeg and libopus builds.
- A piece has one scale and meter. Tempo changes occur on section boundaries. The kits and voices use Blood's `audio` package.
- A mono file counts as heard from two speakers, so it is as loud as the same sound in stereo. Meters that count one channel, such as `ffmpeg -af ebur128` without `dualmono=true`, read 3 LU less.
- Loudness is defined over 400 ms. A shorter sound is measured as if silence followed it.
- Hashes hold for one version of the program and of Blood's `audio` package. A newer one may sound slightly different.

## Layout

| Path | What |
|---|---|
| `src/tools.blood` | The table of commands. Help, MCP schemas and argument checks come from it. |
| `src/ops.blood` | What each command does. `cli.blood` and `mcp.blood` only translate. |
| `src/voices.blood`, `project.blood` | The fields of sounds and music, and changes to a project. |
| `src/synth.blood`, `check.blood`, `picture.blood` | Synthesis on top of `audio` and `audio.sfx`, the checks, the picture. |
| `src/player.blood` | The WebAudio player that `export` writes. |
| `src/effects.blood`, `presets.blood` | Layer processing and editable recipes. |
| `src/mix.blood`, `review.blood`, `schema.blood` | Timed mix, bank checks, comparisons and JSON schemas. |
| `tests/`, `tools/`, `examples/` | Outside tests, build and measuring scripts, the showcase. |

All sounds and pictures here are original and synthesised. MIT license, see [LICENSE](LICENSE).
