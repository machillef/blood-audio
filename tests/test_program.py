"""Runs the built program from outside: both doors, files, pictures, the usage log, players and the web export.

    python3 -m unittest discover -s tests          (after tools/build.sh)

BLOOD_AUDIO names another binary. The web player test needs node and says so when it skips.
"""
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
from queue import Queue
import shutil
import stat
import struct
import subprocess
import tempfile
from threading import Thread
import unittest
import wave
import zlib

ROOT = Path(__file__).resolve().parent.parent
PROGRAM = os.environ.get("BLOOD_AUDIO", str(ROOT / "build" / "blood-audio"))
CHROME = os.environ.get("BLOOD_AUDIO_CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
SHOWCASE = ROOT / "examples" / "lantern-hollow"
RENDERS = ROOT / "docs" / "renders"
os.environ["BLOOD_AUDIO_NO_LOG"] = "1"  # keeps test calls out of the usage log of whoever runs them

CHANGES = [
    {"do": "sound", "id": "hit", "variations": 3, "vary": {"pitch": 2, "gain": 2, "time": 8}, "channels": 1, "lufs": -22, "layers": [{"voice": "tap", "hz": 220, "ms": 120}, {"voice": "brush", "hz": 2500, "ms": 60, "gain": -6}]},
    {"do": "sound", "id": "ping", "lufs": -22, "layers": [{"voice": "chime", "hz": "E6", "ms": 200, "pan": 0.2}]},
    {"do": "music", "id": "loop", "bpm": 150, "bars": 1, "tracks": [{"voice": "string", "steps": "1.3.5.3.8.5.3.1.", "gain": -3}, {"voice": "drum", "role": "kick", "steps": "x...x..."}]},
]


def cli(*args, ok=True, **more):
    r = subprocess.run([PROGRAM, *map(str, args)], capture_output=True, text=True, timeout=120, **more)
    assert r.returncode == (0 if ok else 1), (args, r.returncode, r.stdout, r.stderr)
    return json.loads(r.stdout)


def mcp(calls, **more):
    lines = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, {"jsonrpc": "2.0", "method": "notifications/initialized"}]
    lines += [{"jsonrpc": "2.0", "id": i + 1, "method": "tools/call", "params": {"name": n, "arguments": a}} for i, (n, a) in enumerate(calls)]
    r = subprocess.run([PROGRAM, "mcp"], input="".join(json.dumps(x) + "\n" for x in lines), capture_output=True, text=True, timeout=120, **more)
    answers = [json.loads(x) for x in r.stdout.splitlines()]
    assert [a["id"] for a in answers] == list(range(len(calls) + 1)), r.stdout[:2000]
    return [a["result"] for a in answers[1:]]


def samples(path):
    """All samples of a 16-bit .wav as numbers from -1 to 1, one list for each channel."""
    with wave.open(str(path)) as w:
        assert w.getsampwidth() == 2 and w.getframerate() == 48000
        n, flat = w.getnchannels(), struct.unpack(f"<{w.getnframes() * w.getnchannels()}h", w.readframes(w.getnframes()))
    return [[x / 32768 for x in flat[c::n]] for c in range(n)]


def tone(path, turns=440, level=0.3, frames=48000, width=2, rate=48000, channels=2):
    full = 2 ** (8 * width - 1) - 1
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels), w.setsampwidth(width), w.setframerate(rate)
        w.writeframes(b"".join(round(level * full * math.sin(math.tau * turns * i / frames)).to_bytes(width, "little", signed=True) * channels for i in range(frames)))
    return path


def pixels(data):
    """Size and rows of an 8-bit PNG, decoded without help to check the encoder as well."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    at, packed = 8, b""
    while at < len(data):
        n, kind = struct.unpack_from(">I4s", data, at)
        body = data[at + 8 : at + 8 + n]
        assert zlib.crc32(kind + body) == struct.unpack_from(">I", data, at + 8 + n)[0]
        if kind == b"IHDR":
            w, h, depth, form = struct.unpack_from(">IIBB", body)
            assert depth == 8 and form in (2, 6)
        if kind == b"IDAT":
            packed += body
        at += 12 + n
    size = 3 if form == 2 else 4
    raw, step, last, rows = zlib.decompress(packed), w * size, bytearray(w * size), []
    for y in range(h):
        mode, line = raw[y * (step + 1)], bytearray(raw[y * (step + 1) + 1 : (y + 1) * (step + 1)])
        for i in range(step):
            a, b, c = line[i - size] if i >= size else 0, last[i], last[i - size] if i >= size else 0
            near = min((abs(b - c), 0, a), (abs(a - c), 1, b), (abs(a + b - 2 * c), 2, c))[2]
            line[i] = (line[i] + (0, a, b, (a + b) // 2, near)[mode]) & 255
        rows.append(bytes(line))
        last = line
    return w, h, [[tuple(r[i : i + 3]) for i in range(0, step, size)] for r in rows]


class Program(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.file = self.dir / "g.json"

    def start(self, changes=CHANGES):
        cli("open", self.file, "--new", "--name", "g")
        return cli("edit", self.file, "--changes", "-", input=json.dumps(changes))

    def test_strict_qa_and_migration(self):
        self.file.write_text('{"sounds":[{"id":"s","layers":[]}]}')
        before = self.file.read_bytes()
        cli("migrate", self.file, "--dry")
        self.assertEqual(before, self.file.read_bytes())
        cli("migrate", self.file)
        self.assertEqual(json.loads(self.file.read_text())["version"], 1)
        for name in ("validate", "qa", "audit", "render", "export"):
            args = ["--out", self.dir / "no"] if name in ("render", "export") else []
            self.assertEqual(cli(name, self.file, "--strict", *args, ok=False)["error"]["code"], "qa_failed")
        self.assertFalse((self.dir / "no").exists())
        for field in ('"version":2', '"sounds":[{"id":"s","layers":[],"allow":["silent"]}]',
                      '"music":[{"id":"m","bars":1,"tracks":[{"voice":"glass","steps":"1","from":2}]}]'):
            self.file.write_text("{" + field + "}")
            self.assertIn("error", cli("open", self.file, ok=False))

    def test_recipes_schemas_and_mcp_reports(self):
        cli("open", self.file, "--new")
        names = cli("preset")["presets"]
        self.assertGreaterEqual(len(set(names)), 30)
        recipe = cli("preset", self.file, "--type", "step.stone", "--size", "small", "--power", 0.75, "--dry")
        self.assertEqual(cli("inspect", self.file)["sounds"], [])
        cli("edit", self.file, "--changes", json.dumps(recipe["recipe"]))
        args = {"file": str(self.file)}
        calls = [("audit", args), ("budget", args), ("similarity", args), ("fix", args),
                 ("compare", {**args, "id": "step_stone", "second": "step_stone"}),
                 ("mix", {**args, "scenario": [{"at": 0, "id": "step_stone"}]}),
                 ("migrate", {**args, "dry": True}), ("preset", {}), ("schema", {"changes": True})]
        for (cmd, params), result in zip(calls, mcp(calls)):
            self.assertNotIn("isError", result)
            words = [cmd]
            if "file" in params:
                words.append(self.file)
            for name, val in params.items():
                if name != "file":
                    words.extend(["--" + name, val if isinstance(val, str) else json.dumps(val)])
            self.assertEqual(cli(*words), result["structuredContent"])
            self.assertEqual(json.loads(result["content"][0]["text"]), result["structuredContent"])
        schema = cli("schema")
        self.assertIn("fx", schema["$defs"])
        self.assertEqual(len(schema["$defs"]["layer"]["oneOf"]), 21)

    def test_nested_patch_deletions(self):
        self.start([{"do":"sound","id":"s","vary":{"pitch":1,"time":3},
                     "layers":[{"voice":"tone","fx":{"highpass":100,"attack":5}}]}])
        edits = [{"do":"sound","id":"s","vary":{"pitch":None}},
                 {"do":"layer","of":"s","id":"tone","fx":{"highpass":None}}]
        cli("edit", self.file, "--changes", json.dumps(edits))
        sound = json.loads(self.file.read_text())["sounds"][0]
        self.assertEqual(sound["vary"], {"time":3})
        self.assertEqual(sound["layers"][0]["fx"], {"attack":5})
        schema = cli("schema", "--changes")
        for edit, key, field in zip(edits, ("vary","fx"), ("pitch","highpass")):
            variant = next(v["properties"] for v in schema["items"]["oneOf"] if v["properties"]["do"]["const"] == edit["do"])
            ref = variant[key]["anyOf"][0]["$ref"].split("/")[-1]
            self.assertIn({"type":"null"}, schema["$defs"][ref]["properties"][field]["anyOf"])
            self.assertEqual(schema["$defs"][key]["properties"][field]["type"], "number")

    def test_sample_trim_inside_a_longer_sound(self):
        # At 125 ms this wave is at a peak. The second layer keeps the mix open past the cut.
        tone(self.dir / "source.wav", turns=442)
        self.start([{"do":"sound","id":"s","layers":[{"voice":"sample","file":"source.wav","ms":125},
                                                      {"voice":"tone","at":200,"ms":100}]}])
        clip = cli("render", self.file, "--out", self.dir / "out")["files"][0]
        for ch in samples(clip["file"]):
            self.assertGreater(max(map(abs, ch[5400:5760])), 0.01)
            self.assertLess(abs(ch[5999] - ch[6000]), 0.001)

    def test_sample_effects_and_cache_invalidation(self):
        wav = tone(self.dir / "voice.wav", rate=44100, frames=11025, turns=110, channels=1)
        effects = {"highpass":80,"lowpass":9000,"lfo":5,"vibrato":0.2,"wobble":1,"attack":10,
                   "decay":80,"sustain":0.5,"release":60,"distortion":0.1,"eq_db":2,"delay":90,"space":"room"}
        self.start([{"do":"sound","id":"v","channels":1,"layers":[{"voice":"sample","file":"voice.wav","fx":effects}]}])
        cache = self.dir / "cache"
        args = ["render", self.file, "--out", self.dir / "out", "--bits", 24]
        original = cli(*args)
        self.assertGreater(original["files"][0]["seconds"], 0.25)
        self.assertEqual(cli("budget", self.file, "--bits", 24)["wav_bytes"], original["files"][0]["bytes"])
        for _ in range(2):
            self.assertEqual(original, cli(*args, "--cache", cache))
        next(cache.glob("*.wav")).write_bytes(b"interrupted")
        self.assertEqual(original, cli(*args, "--cache", cache))
        tone(wav, turns=210)
        self.assertNotEqual(original["files"][0]["hash"], cli(*args, "--cache", cache)["files"][0]["hash"])
        wav.unlink()
        self.assertEqual(cli(*args, "--cache", cache, ok=False)["error"]["code"], "no_file")

    def test_duplicates_repairs_and_voice_policy(self):
        self.start([{"do":"sound","id":"ping","variations":2,"cooldown":50,"priority":90,"layers":[{"voice":"tone","at":85}]},
                    {"do":"sound","id":"tap","priority":10,"layers":[{"voice":"tap"}]}])
        self.assertTrue(cli("similarity",self.file,"--id","ping")["pairs"][0]["identical"])
        before = self.file.read_bytes()
        proposed = cli("fix", self.file)
        self.assertTrue(proposed["dry"])
        self.assertEqual(self.file.read_bytes(), before)
        cli("fix", self.file, "--dry", "false")
        self.assertFalse(cli("validate",self.file,"--id","ping")["findings"])
        events = [{"id":"ping","at":0},{"id":"ping","at":5},{"id":"tap","at":15}]
        data = cli("mix", self.file, "--scenario", json.dumps(events), "--limit", 1)
        self.assertEqual([x["reason"] for x in data["dropped"]],["cooldown","priority"])
        overload = [{"id":"tap","at":0,"gain":6}] * 8
        data = cli("mix", self.file, "--scenario", json.dumps(overload), "--out", self.dir / "mix.wav")
        self.assertGreater(data["pre"]["true_peak"],0)
        self.assertLess(data["post"]["true_peak"],0)
        self.assertIsNotNone(data["first_over_ms"])
        self.assertEqual(data["risks"][0]["risk"],"repeat")

    @unittest.skipUnless(CHROME, "needs Chrome or Chromium")
    def test_web_audio_in_chrome(self):
        replies = Queue()

        class Handler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(204)
                self.end_headers()
                replies.put(json.loads(body))

        for codec in (["wav", "opus"] if shutil.which("ffmpeg") else ["wav"]):
            with self.subTest(codec=codec):
                bank = self.dir / codec
                cli("export", ROOT / "examples" / "transit.json", "--out", bank, "--codec", codec,
                    "--strict", "--cache", self.dir / "cache")
                shutil.copyfile(ROOT / "tests" / "web_audio.html", bank / "index.html")
                with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=bank)) as server:
                    worker = Thread(target=server.serve_forever, daemon=True)
                    worker.start()
                    try:
                        with subprocess.Popen([CHROME, "--headless", "--no-first-run", "--disable-background-networking",
                                               f"--user-data-dir={self.dir / ('profile-' + codec)}",
                                               f"http://127.0.0.1:{server.server_port}/"], stderr=subprocess.DEVNULL) as chrome:
                            try:
                                result = replies.get(timeout=30)
                            finally:
                                chrome.terminate()
                    finally:
                        server.shutdown()
                        worker.join()
                self.assertNotIn("error", result)
                self.assertTrue(result["unloaded"] and result["skipped"] and result["blocked"])
                self.assertEqual(result["nextBar"], 2)
                self.assertAlmostEqual(result["beat"], 2 + 60 / 144)
                self.assertTrue(0.1 < result["peak"] <= 0.85)
                self.assertGreater(min(result["before"], result["after"]), 0.01)
                self.assertEqual(result["frames"], result["expected"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg with libopus")
    def test_opus_and_tempo_sections(self):
        p = ROOT / "examples" / "transit.json"
        a,b = [cli("export", p, "--out", self.dir / d, "--cache", self.dir/"cache", "--codec", "opus", "--strict") for d in "ab"]
        self.assertEqual(a["manifest"], b["manifest"])
        self.assertEqual(a["warnings"], 0)
        music = a["manifest"]["music"]["night"]
        self.assertEqual([s["frame"] for s in music["sections"]],[0,96000,256000])
        self.assertEqual(music["files"][0]["frames"],352000)
        self.assertEqual(len(a["decoded_checks"]),7)
        self.assertTrue(all(x["seam"]["jump"] < 0.02 or x["seam"]["jump"] <= 2*x["seam"]["steepest_near"]
                            for x in a["decoded_checks"] if "seam" in x))
        self.assertLess(a["bytes"],500000)

    def test_both_doors_give_the_same_answers_and_files(self):
        calls = [
            ("open", {"file": "g.json", "new": True, "name": "g"}), ("edit", {"file": "g.json", "changes": CHANGES}), ("edit", {"file": "g.json", "dry": True, "changes": [{"do": "layer", "of": "hit", "id": "tap", "hz": 300}]}),
            ("open", {"file": "g.json"}), ("inspect", {"file": "g.json"}), ("inspect", {"file": "g.json", "id": "loop"}), ("validate", {"file": "g.json"}), ("qa", {"file": "g.json", "lufs": -30, "peak": -3}),
            ("render", {"file": "g.json", "out": "w", "stems": True}), ("render", {"file": "g.json", "id": "hit", "variations": 6, "out": "six", "bits": 24}), ("inspect", {"file": "w/loop.wav", "loop": True}),
            ("visualize", {"file": "g.json", "out": "all.png"}), ("visualize", {"file": "w/loop.wav", "loop": True, "out": "loop.png", "width": 900}), ("export", {"file": "g.json", "out": "web"}),
            ("edit", {"file": "g.json", "changes": [{"do": "remove", "id": "nope"}]}), ("render", {"file": "none.json"}), ("qa", {"file": "g.json", "id": "nope"}), ("open", {"file": "g.json", "color": "red"}),
        ]
        one, two = self.dir / "one", self.dir / "two"
        one.mkdir(), two.mkdir()
        answers = mcp(calls, cwd=two)
        for (name, args), answer in zip(calls, answers):
            words = [name, args["file"]]
            for k, v in args.items():
                if k != "file":
                    words += [f"--{k}"] if v is True else [f"--{k}", json.dumps(v) if isinstance(v, list) else str(v)]
            r = subprocess.run([PROGRAM, *words], capture_output=True, text=True, cwd=one)
            self.assertEqual(r.returncode, 1 if answer.get("isError") else 0, words)
            if "color" in args:  # each door names an argument the way it is written there
                self.assertIn("bad_argument", r.stdout)
                continue
            self.assertEqual(json.loads(r.stdout), json.loads(answer["content"][0]["text"]), words)
            if name == "visualize":
                self.assertEqual(base64.b64decode(answer["content"][1]["data"]), (one / args["out"]).read_bytes())
        self.assertEqual([bool(a.get("isError")) for a in answers], [False] * 14 + [True] * 4)
        files = [sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()) for d in (one, two)]
        self.assertEqual(files[0], files[1])
        self.assertGreater(len(files[0]), 25)
        for f in files[0]:
            self.assertEqual((one / f).read_bytes(), (two / f).read_bytes(), f)

    def test_both_doors_list_the_same_commands(self):
        r = subprocess.run([PROGRAM, "mcp"], input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n', capture_output=True, text=True)
        listed = json.loads(r.stdout)["result"]["tools"]
        self.assertEqual([t["name"] for t in listed], "guide open edit inspect validate qa render visualize play export usage schema migrate preset compare similarity audit budget fix mix".split())
        top = subprocess.run([PROGRAM, "--help"], capture_output=True, text=True).stdout
        for t in listed:
            self.assertIn(f"\n  {t['name']} ", top)
            page = subprocess.run([PROGRAM, t["name"], "--help"], capture_output=True, text=True).stdout
            for name, about in t["inputSchema"]["properties"].items():
                self.assertIn(about["description"], page, name)
        guide = subprocess.run([PROGRAM, "guide"], capture_output=True, text=True).stdout
        self.assertEqual(guide, mcp([("guide", {})])[0]["content"][0]["text"])

    def test_guide_refuses_what_it_does_not_take(self):
        for args in (("guide", "--bogus", "x"), ("guide", "stray")):
            self.assertEqual(cli(*args, ok=False)["error"]["code"], "bad_argument")
        self.assertTrue(mcp([("guide", {"bogus": "x"})])[0]["isError"])

    def test_no_name_leads_out_of_the_folder(self):
        for part, voice in (("sounds", {"layers": [{"id": "x/../../victim", "voice": "tap"}]}), ("music", {"bars": 1, "tracks": [{"id": "x/../../victim", "voice": "chip", "steps": "1..."}]})):
            self.file.write_text(json.dumps({part: [{"id": "a", **voice}]}))
            self.assertEqual(cli("render", self.file, "--stems", "--out", self.dir / "deep" / "w", ok=False)["error"]["code"], "bad_value")
        self.assertEqual([p.name for p in self.dir.rglob("*")], ["g.json"])

    def test_play_refuses_long_sounds_before_it_copies_them(self):
        long = self.dir / "long.wav"
        with wave.open(str(long), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(48000), w.writeframes(bytes(2 * 48000 * 90))
        with subprocess.Popen([PROGRAM, "play", long, "--times", "20"], stdout=subprocess.PIPE, env={**os.environ, "PATH": ""}) as p:
            error = json.loads(p.stdout.read())["error"]
            _, status, use = os.wait4(p.pid, 0)
            p.returncode = os.waitstatus_to_exitcode(status)
        self.assertEqual((p.returncode, error["code"]), (1, "bad_argument"))
        self.assertIn("1800 seconds", error["says"])
        # The number starts at what this Python holds, up to 200 MB. 20 copies would be 690 MB on their own.
        self.assertLess(use.ru_maxrss, 400_000)

    def test_same_project_same_bytes_and_every_take_differs(self):
        self.start()
        a, b = (cli("render", self.file, "--out", self.dir / d)["files"] for d in "ab")
        self.assertEqual([f["hash"] for f in a], [f["hash"] for f in b])
        self.assertEqual([Path(f["file"]).name for f in a], ["hit.1.wav", "hit.2.wav", "hit.3.wav", "ping.wav", "loop.wav"])
        self.assertEqual(len({f["hash"] for f in a}), 5)
        more = cli("render", self.file, "--id", "hit", "--variations", 8, "--out", self.dir / "c")["files"]
        self.assertEqual(len({f["hash"] for f in more}), 8)
        # Asking for more takes does not change the ones there were.
        self.assertEqual([f["hash"] for f in more[:3]], [f["hash"] for f in a[:3]])
        one = cli("render", self.file, "--id", "hit", "--variation", 2, "--out", self.dir / "two.wav")["files"]
        self.assertEqual(one[0]["hash"], a[1]["hash"])

    def test_files_are_what_the_answers_say(self):
        self.start()
        files = {f["clip"]: f for f in cli("render", self.file, "--out", self.dir / "w")["files"]}
        for clip, channels in (("hit.1", 1), ("ping", 2), ("loop", 2)):
            wav = samples(files[clip]["file"])
            self.assertEqual((len(wav), files[clip]["channels"]), (channels, channels))
            self.assertAlmostEqual(len(wav[0]) / 48000, files[clip]["seconds"], delta=0.001)
            peak = 20 * math.log10(max(abs(x) for c in wav for x in c))
            self.assertLess(peak, files[clip]["true_peak"] + 0.05)
            self.assertGreater(peak, files[clip]["true_peak"] - 1.5)
            again = cli("inspect", files[clip]["file"])
            self.assertEqual(again["hash"], files[clip]["hash"])
            self.assertAlmostEqual(again["lufs"], files[clip]["lufs"], delta=0.06)
        # One bar of 4/4 at 150 bpm. The step over the seam is no larger than those next to it.
        left = samples(files["loop"]["file"])[0]
        self.assertEqual(len(left), 76800)
        near = [abs(a - b) for a, b in zip(left[:240], left[1:241])] + [abs(a - b) for a, b in zip(left[-241:], left[-240:])]
        self.assertLessEqual(abs(left[-1] - left[0]), max(0.02, 2 * max(near)))

    def test_stems_add_up(self):
        self.start([{"do": "sound", "id": "s", "lufs": -30, "layers": CHANGES[0]["layers"]}])
        made = cli("render", self.file, "--stems", "--out", self.dir / "w")
        self.assertEqual([s["stem"] for s in made["stems"]], ["tap", "brush"])
        parts, mix = [samples(s["file"])[0] for s in made["stems"]], samples(made["files"][0]["file"])[0]
        # This quiet sound stays clear of the limiter, so the mix is the sum of its stems times one number.
        both = [a + b for a, b in zip(*parts)][: len(mix)]
        k = sum(a * b for a, b in zip(both, mix)) / sum(a * a for a in both)
        # Its first and last milliseconds are faded.
        self.assertLess(max(abs(a * k - b) for a, b in list(zip(both, mix))[100:-600]), 0.002)

    def test_qa_judges_files_from_elsewhere(self):
        codes = lambda *a: [f["code"] for f in cli("qa", *a)["findings"]]
        good = tone(self.dir / "good.wav")
        self.assertEqual(codes(good, "--loop"), [])
        self.assertEqual(codes(good, "--lufs", -30), ["too_loud"])
        self.assertIn("true_peak", codes(good, "--peak", -12))
        self.assertIn("seam", codes(tone(self.dir / "cut.wav", turns=440.25), "--loop"))
        self.assertIn("clipped", codes(tone(self.dir / "hot.wav", level=1.0)))
        self.assertEqual(codes(tone(self.dir / "none.wav", level=0)), ["silent"])
        self.assertFalse(cli("validate", self.dir / "none.wav")["passed"])
        for width, rate, channels in ((2, 44100, 1), (3, 48000, 2), (4, 22050, 1)):
            seen = cli("inspect", tone(self.dir / "x.wav", width=width, rate=rate, channels=channels, frames=rate))
            self.assertEqual([seen[k] for k in ("bits", "sample_rate", "channels", "seconds")], [width * 8, rate, channels, 1])
            self.assertAlmostEqual(seen["true_peak"], 20 * math.log10(0.3), delta=0.1)

    def test_pictures_are_real_and_show_the_sound(self):
        self.start()
        shot = cli("visualize", self.file)
        self.assertEqual(shot["picture"], str(self.dir / "g.png"))
        w, h, rows = pixels(Path(shot["picture"]).read_bytes())
        self.assertEqual((w, h, len(shot["clips"])), (shot["width"], shot["height"], 5))
        self.assertGreater(len({p for r in rows[::7] for p in r[::3]}), 100)
        # A sine is one bright line in the spectrogram, at half the height for its pitch near 900 Hz.
        cli("visualize", tone(self.dir / "t.wav", turns=900), "--loop", "--out", self.dir / "t.png")
        w, h, rows = pixels((self.dir / "t.png").read_bytes())
        column = [sum(rows[y][w // 2]) for y in range(h // 2, h - 80)]
        self.assertGreater(max(column), 500)
        self.assertLess(sorted(column)[len(column) // 2], 150)

    def test_wrong_input_is_an_answer_and_not_a_crash(self):
        self.start()
        before = self.file.read_bytes()
        bad, cut = self.dir / "bad.json", self.dir / "cut.wav"
        bad.write_text('{"sounds": [')
        cut.write_bytes(tone(self.dir / "t.wav").read_bytes()[:30])
        for args, code in [
            (("sing",), "bad_command"), (("open",), "bad_argument"), (("open", self.dir / "none.json"), "no_file"), (("open", self.file, "--new"), "file_exists"), (("open", bad), "bad_project"), (("open", self.dir), "no_file"),
            (("edit", self.file, "--changes", "[{"), "bad_argument"), (("edit", self.file, "--changes", "@none.json"), "no_file"), (("edit", self.file, "--changes", '[{"do":"sound","id":"hit","lufs":"loud"}]'), "bad_value"),
            (("render", self.file, "--id", "x"), "no_id"), (("render", self.file, "--bits", "12"), "bad_argument"), (("render", self.file, "--out"), "bad_argument"), (("render", self.file, "extra"), "bad_argument"),
            (("qa", cut), "bad_wav"), (("inspect", self.file, "--loop"), "bad_argument"), (("visualize", self.file, "--width", 9), "bad_argument"), (("export", self.file, "--out", self.file), "no_write"),
        ]:
            error = cli(*args, ok=False)["error"]
            self.assertEqual(error["code"], code, (args, error))
            self.assertTrue(error["says"])
        self.assertEqual(self.file.read_bytes(), before)
        # The server answers nonsense and goes on.
        r = subprocess.run([PROGRAM, "mcp"], input='nonsense\n[]\n{"jsonrpc":"2.0","id":1,"method":"dance"}\n{"jsonrpc":"2.0","id":2,"method":"ping"}\n', capture_output=True, text=True)
        a = [json.loads(x) for x in r.stdout.splitlines()]
        self.assertEqual([x.get("error", {}).get("code") for x in a], [-32700, -32700, -32601, None])

    def test_usage_log_is_private(self):
        home = self.dir / "state"
        env = {**os.environ, "XDG_STATE_HOME": str(home), "HOME": str(self.dir)}
        env.pop("BLOOD_AUDIO_LOG_FILE", None)
        off = {**env, "BLOOD_AUDIO_NO_LOG": "1"}
        on = {k: v for k, v in env.items() if k != "BLOOD_AUDIO_NO_LOG"}
        cli("open", self.file, "--new", "--name", "secretname", env=off)
        self.assertFalse(home.exists())
        cli("open", self.file, env=on)
        cli("qa", self.dir / "secretfile.wav", ok=False, env=on)
        cli("secretcommand", ok=False, env=on)
        mcp([("inspect", {"file": str(self.file)})], env=on)
        log = home / "blood-audio" / "usage.jsonl"
        self.assertEqual([stat.S_IMODE(p.stat().st_mode) for p in (log.parent, log)], [0o700, 0o600])
        rows = [json.loads(x) for x in log.read_text().splitlines()]
        self.assertEqual([(r["surface"], r["cmd"], r["ok"], r.get("err")) for r in rows], [("cli", "open", True, ""), ("cli", "qa", False, "no_file"), ("cli", "unknown", False, "bad_command"), ("mcp", "inspect", True, "")])
        self.assertNotIn("secret", log.read_text())
        self.assertNotIn(str(self.dir), log.read_text())
        self.assertLessEqual({k for r in rows for k in r}, {"ts", "tool", "surface", "cmd", "ms", "ok", "err"})
        cli("usage", env=on)

    def test_play_works_with_a_player_and_fails_politely_without(self):
        self.start()
        bin_ = self.dir / "bin"
        bin_.mkdir()
        env = {**os.environ, "PATH": str(bin_), "XDG_RUNTIME_DIR": str(self.dir)}
        self.assertEqual(cli("play", self.file, "--id", "ping", ok=False, env=env)["error"]["code"], "no_player")
        fake = bin_ / "pw-play"
        fake.write_text(f'#!/bin/sh\n/bin/cp "$1" "{self.dir}/heard.wav"\n')
        fake.chmod(0o755)
        said = cli("play", self.file, "--id", "loop", "--times", 2, env=env)
        self.assertEqual((said["played"], said["player"], len(samples(self.dir / "heard.wav")[0])), ("loop", "pw-play", 2 * 76800))
        fake.write_text("#!/bin/sh\nexit 1\n")
        self.assertEqual(cli("play", self.file, "--id", "ping", ok=False, env=env)["error"]["code"], "no_device")
        self.assertEqual(list(self.dir.glob("blood-audio-*.wav")), [])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_web_player_loads_the_export(self):
        self.start()
        web = self.dir / "web"
        said = cli("export", self.file, "--out", web)
        manifest = json.loads((web / "manifest.json").read_text())
        self.assertEqual(manifest, said["manifest"])
        self.assertEqual({p.name for p in web.iterdir()}, {"manifest.json", "blood-audio.js"} | {f["file"] for part in ("sounds", "music") for x in manifest[part].values() for f in x["files"]})
        # Enough of WebAudio to see what the player asks of it.
        (self.dir / "try.mjs").write_text("""
import { readFile } from "node:fs/promises";
const log = [];
class Node { constructor(c, o = {}) { Object.assign(this, o); } connect(to) { return to; } start() { log.push(["start", this.buffer.bytes, !!this.loop]); } stop() { log.push(["stop"]); } }
const param = (value) => ({ value, setValueAtTime() { return this; }, linearRampToValueAtTime() { return this; }, cancelScheduledValues() { return this; } });
globalThis.AudioBufferSourceNode = Node; globalThis.StereoPannerNode = Node;
globalThis.GainNode = class extends Node { constructor(c, o) { super(c, o); this.gain = param(o.gain); } };
globalThis.fetch = async (p) => { try { const b = await readFile(p); return { ok: true, json: async () => JSON.parse(b), arrayBuffer: async () => b }; } catch { return { ok: false, status: 404 }; } };
const context = { currentTime: 0, destination: {}, resume: async () => {}, decodeAudioData: async (b) => ({ bytes: b.length }) };
const { loadBank } = await import(process.argv[2] + "/blood-audio.js");
const bank = await loadBank(process.argv[2], { context });
await bank.resume();
let last = null, repeats = 0;
for (let i = 0; i < 40; i++) { const { buffer } = bank.play("hit", { pan: 0.1 }).source; if (buffer === last) repeats++; last = buffer; }
log.length = 0;
bank.play("hit", { variation: 2 }); bank.music("loop"); bank.music("loop"); bank.stopMusic();
let refused = ""; try { bank.play("nope"); } catch (e) { refused = e.message; }
let missing = ""; try { await loadBank(process.argv[2] + "/none", { context }); } catch (e) { missing = e.message; }
console.log(JSON.stringify({ log, repeats, refused, missing }));
""")
        (self.dir / "package.json").write_text('{"type":"module"}')
        r = subprocess.run(["node", self.dir / "try.mjs", web], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        size = lambda name: (web / name).stat().st_size
        # The replacement starts at the same audio time; only a successful start displaces a voice.
        self.assertEqual(got["log"], [["start", size("hit.2.wav"), False], ["stop"], ["start", size("loop.wav"), True], ["stop"], ["start", size("loop.wav"), True], ["stop"]])
        self.assertEqual(got["repeats"], 0)
        self.assertIn('no "nope"', got["refused"])
        self.assertIn("404", got["missing"])

    def test_the_showcase_is_up_to_date_and_clean(self):
        cli("open", self.file, "--new", "--name", "Lantern Hollow")
        made = cli("edit", self.file, "--changes", f"@{SHOWCASE / 'changes.json'}")
        self.assertEqual((made["passed"], made["errors"], made["warnings"]), (True, 0, 0))
        self.assertEqual(self.file.read_bytes(), (SHOWCASE / "lantern-hollow.json").read_bytes())
        files = {Path(f["file"]).name: f for f in cli("render", self.file, "--out", self.dir / "w")["files"]}
        kept = sorted(RENDERS.glob("*.wav"))
        self.assertGreater(len(kept), 6)
        for wav in kept:
            self.assertEqual(wav.read_bytes(), Path(files[wav.name]["file"]).read_bytes(), wav.name)
            seen = cli("qa", wav, "--lufs", files[wav.name]["lufs"], *["--loop"] * (wav.name == "theme.wav"))
            self.assertEqual((seen["passed"], seen["findings"]), (True, []), wav.name)


if __name__ == "__main__":
    unittest.main()
