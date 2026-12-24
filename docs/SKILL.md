---
name: blood-audio
description: Make, check, draw and render game sound effects and seamless music loops from JSON files using blood-audio, over MCP or the command line. Use to design a sound with variations or a short loop, to measure loudness, true peak, clicks and loop seams of any .wav, to see a sound as a wave and spectrogram, or to export a sound bank for a web game.
---

# blood-audio

A project is one JSON file with `sounds` and `music`. Everything is synthesised, no samples. MCP tools and CLI commands have the same names, arguments and answers.

- **MCP tools listed?** Use them. `visualize` shows you the picture directly. Give `out` as well to keep a PNG.
- **Otherwise** run `blood-audio COMMAND FILE [--argument value]`. The picture goes to a PNG that you then open. `blood-audio COMMAND --help` lists every argument.

Call `guide` once before your first sound. It has every voice with its fields, the units and an example.

## Workflow

1. **Look first.** `inspect` an existing project or `.wav` before you change or replace it. For a new project, `open` with `new`.
2. **Edit in one batch.** `edit` takes a list of changes that all land or all fail. Its answer names the findings that the changes caused and the ones they fixed, and how loudness and peak moved. `dry` tries without writing.
3. **Look at it.** You cannot hear the sound, so `visualize` it: does it start at once, does the energy sit where you meant it, do the variations differ, does the loop join?
4. **Validate.** Fix every error. For each warning, change the sound, or list the code in its `allow` when it is intended.
5. **Render** `.wav` files, or `export` a folder for a web game.

```bash
blood-audio open audio.json --new
blood-audio edit audio.json --changes @changes.json
blood-audio visualize audio.json --id pickup --out look.png
blood-audio validate audio.json
blood-audio render audio.json --out sounds
blood-audio qa music.wav --loop --lufs -16      # any .wav, also from elsewhere
```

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

## Good to know

- A clean `validate` means the file is technically sound. It does not mean that it sounds good. Say so to the user, and let them listen (`play`, or the `.wav`).
- The first take is exactly what is written. `vary` only moves the others.
- `channels` 1 for effects that the game places in space, such as footsteps.
- The same file gives the same bytes. Compare the `hash` values to see whether a change touched a sound.
- `play` needs a sound server on this machine. Everything else works without one.
