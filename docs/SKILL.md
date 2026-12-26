---
name: blood-audio
description: Author procedural audio, arrange adaptive music, process local WAV recordings, audit sound banks, simulate timed mixes and export WAV or Opus for apps, media and games. Use blood-audio via MCP or CLI for headless synthesis, measurement, visualization and delivery.
---

# blood-audio

A version 1 project has `sounds` and `music`. MCP tools and CLI commands share names, arguments and results. Prefer `structuredContent`. Use `schema` for a project schema, `schema` with `changes: true` for edit batches. `migrate` upgrades unversioned projects; try `dry` first.

- **MCP tools listed?** Use them. `visualize` shows you the picture directly. Give `out` as well to keep a PNG.
- **Otherwise** run `blood-audio COMMAND FILE [--argument value]`. The picture goes to a PNG that you then open. `blood-audio COMMAND --help` lists every argument.

Call `guide` once before your first sound. It has every voice with its fields, the units and an example.

## Workflow

1. **Look first.** `inspect` an existing project or `.wav` before you change or replace it. For a new project, `open` with `new`.
2. **Edit in one batch.** `edit` takes a list of changes that all land or all fail. Its answer names the findings that the changes caused and the ones they fixed, and how loudness and peak moved. `dry` tries without writing.
3. **Look at it.** You cannot hear the sound, so `visualize` it: does it start at once, does the energy sit where you meant it, do the variations differ, does the loop join?
4. **Validate.** Use `audit` on banks. Read `passed`, including when a command exits successfully. `strict` fails on errors before writing deliverables. Only intentional warnings can be waived with `allow`.
5. **Render** WAV masters, or `export` a web bank. `codec: "opus"` needs FFmpeg with libopus and checks the decoded files for length and QA. Default WAV needs no encoder. Reuse a trusted local `cache` directory for repeated renders, checks and exports.

```bash
blood-audio open audio.json --new
blood-audio edit audio.json --changes @changes.json
blood-audio visualize audio.json --id pickup --out look.png
blood-audio validate audio.json --strict
blood-audio render audio.json --out sounds
blood-audio qa music.wav --loop --lufs -16      # any .wav, also from elsewhere
```

## Iteration

- List `preset` with no arguments. `preset` with `file`, `type`, optional `size`, `power`, `variations` and `dry: true` returns a normal `recipe` for `edit`. Add layers with `fx` for ADSR, filter and pitch sweeps, LFO, saturation, delay, chorus or reverb. The `sample` voice uses `file` relative to the project. Only use local recordings authorized for the job.
- `compare` with `file`, `id` and `second` gives changes from the first clip to the second. `other` selects a second file. `similarity` screens pairs by level, duration and spectrum; `identical` marks exact sample equality. `budget` estimates decoded memory and WAV payload.
- `fix` defaults to dry. Inspect `changes` and `preview`, then apply selected changes with `edit`. Only explicit `dry: false` asks `fix` to write. Check the entire project again.
- For music use `division: 3` for triplets, `patterns` plus track `sequence` for reuse, `progression` plus track `follow: true` for harmony. Section `bars` must sum to the piece length. Export synchronized pieces with matching names and timing for their sections. Verify internal loop boundaries separately from the whole loop.
- `mix` takes a `scenario` array ordered by `at` (ms) with `id`, optional `gain` (dB), `variation`, `pan`, `distance` and duration `ms`. Give `buses` as a list of `{id, gain, mute}`. Measure dense and sparse timelines. Inspect `pre`, `post`, `first_over_ms`, `peak_voices`, `risks` and `dropped`. Masking flags use a heuristic. The offline master and WebAudio player have different dynamics. See `examples/transit.json` and `examples/transit-events.json` in the repository.

`changes.json`:

```json
[
  { "do": "sound", "id": "pickup", "variations": 3, "vary": { "pitch": 1, "gain": 1 }, "lufs": -20, "layers": [
    { "voice": "chime", "hz": "E6", "ms": 260 },
    { "voice": "tap", "hz": 500, "to": 300, "ms": 40, "gain": -8 }
  ] },
  { "do": "music", "id": "calm", "bpm": 96, "key": "A", "scale": "minor", "bars": 4, "tracks": [
    { "voice": "string", "steps": "1.3.5.3.8.5.3.5. | 6.8.a.8.d.a.8.a." },
    { "voice": "bass", "octave": 2, "steps": "1~~~~~~~1~~~5~~~ | 6~~~~~~~6~~~3~~~", "gain": -4 }
  ] }
]
```

## Findings

| Code | Usual cure |
|---|---|
| `too_quiet` | The sound is too short or spiky for its `lufs`. Lower `lufs`, or add a body that rings longer. |
| `seam` | A foreign `.wav` was cut, not looped. Pieces of a project fold their ring-out into the start. |
| `late_start` | Set `at` of the main layer to 0. |
| `muddy`, `boomy` | Lower the bass, or add a brighter layer above 200 Hz. |
| `harsh` | Lower `bright`, or add body. |
| `cancels` | Pan or detune less. |
| `cut_off`, `dead_tail` | Change `seconds`, or leave it at 0. |
| `duplicate` | Change `vary.pitch` or a layer. Identical takes waste space. |

## Good to know

- A clean `validate` means the file is technically sound. It does not mean that it sounds good. Say so to the user, and let them listen (`play`, or the `.wav`).
- The first take is exactly what is written. `vary` only moves the others.
- `channels` 1 for effects that the game places in space, such as footsteps.
- The same file gives the same bytes. Compare the `hash` values to see whether a change touched a sound.
- `play` needs a sound server on this machine. Everything else works without one.
