# blood-audio Agent Instructions

## Project Goal

Build a clean, reusable, agent-native procedural audio, SFX, and music studio in Blood on top of Blood's built-in `audio` package (`Dep { name: "audio", source: .Blood }`), with **both MCP and CLI on one shared core**.

The product is for agents only. Keep authoring and verification headless. Target general audio work across applications, media, environments and games. Keep integrations optional and independent of any one game or genre. Do not add an editor or a human-facing studio.

## Architecture Rules

- Reuse Blood's standard `audio` package (`core`, `dsp`, `score`, `verify`) rather than rewriting DSP primitives from scratch.
- Keep product logic in Blood; keep any C/FFI surface (Linux audio playback via ALSA/PipeWire, if used) thin, optional, and cleanly isolated so headless rendering, QA, and visualization work without an audio device.
- Expose **both MCP and CLI** over the exact same Blood core operations and schema — never duplicate behavior between CLI and MCP.
- Every patch/bank/score mutation, render, QA report, and waveform/spectrogram visualization must be deterministic, headless, and scriptable so tests and audits run without a human in the loop.
- Keep tests fast, deterministic, and verifiable from a clean checkout.

## Public Repository Hygiene (Strict)

This is a **public** GitHub repository:
- **Never commit** personal emails, usernames/home paths, LAN IPs, private hostnames, secrets, API tokens, or private notes.
- Keep repo-local `git config user.email` set to a GitHub noreply address (`13318164+machillef@users.noreply.github.com`).
- Commit **only** original, procedural, or clearly documented CC0/redistributable fixtures and showcase renders (document any third-party CC0 credits in `CREDITS.md`). Keep binary fixtures small.
- Never add self-hosted GitHub Actions runners or unsafe `pull_request_target` workflows.
- Never commit `.claude/`, `.agents/`, scratchpads, or temporary renders.
