# blood-audio

Sound effects and music loops from JSON, written in [Blood](https://github.com/anomalyco/blood) for agents and scripts. The same 11 commands synthesise, check, draw and export them from the **command line** and over **MCP**, without a sound device.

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

Linux, Blood 0.0.21 and clang.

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
blood-audio validate game.json
blood-audio render game.json --out sounds --stems
blood-audio qa any.wav --loop --lufs -16
blood-audio COMMAND --help                        # every argument
```

As an MCP server, for any client that takes this form:

```json
{ "mcpServers": { "blood-audio": { "command": "/path/to/build/blood-audio", "args": ["mcp"] } } }
```

- **One core.** Both doors read the same command table and call the same function. The tests make the same calls through both and compare answers, projects, `.wav` files and pictures byte for byte.
- **Sounds** are layers of 19 voices: struck wood, glass and metal, taps, air, friction, console chips, plucked strings, choir, brass and more. A sound can have up to 32 variations that stray from the recipe by as much as you allow.
- **Music** is tracks of steps along a scale. A loop folds its ring-out into its start, so it repeats without a seam.
- **Edits are all or nothing.** `edit` takes a list of changes, renders what changed, and answers with the problems that appeared, the ones that went away and how the loudness moved.
- **`validate` and `qa`** find silence, dead channels, clipping, true peaks over the limit, clicks, loop seams, wrong loudness, late starts, cut-off ends, mud, harshness, and channels that cancel out. They also take any `.wav`.
- **`render`** gives the same bytes for the same file. `--stems` writes the layers or instrument groups as well.
- **`export`** writes the `.wav` files, `manifest.json` and `blood-audio.js`, a WebAudio player without dependencies.
- **`play`** hands the sound to `pw-play`, `paplay` or `aplay`, and says so when there is none.

[`docs/SKILL.md`](docs/SKILL.md) is a skill for agents. Copy it to `.claude/skills/blood-audio/SKILL.md` in a project that uses the program, or to where your agent looks for skills.

In a web page:

```js
import { loadBank } from "./audio/blood-audio.js";
const bank = await loadBank("./audio/");
button.onclick = async () => { await bank.resume(); bank.play("step"); bank.music("theme"); };
```

`play` never picks the same variation twice in a row.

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
- A 48 kHz sample rate, 16 or 24 bits, `.wav` only. No recorded samples, no other formats.
- Music has 16th-note steps, one tempo and one scale for each piece. The kits and voices are those of Blood's `audio` package.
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
| `tests/`, `tools/`, `examples/` | Outside tests, build and measuring scripts, the showcase. |

All sounds and pictures here are original and synthesised. MIT license, see [LICENSE](LICENSE).
