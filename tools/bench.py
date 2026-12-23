"""Measure the built program on the showcase and print a Markdown table. Takes under a minute.

    python3 tools/bench.py          (after tools/build.sh, on an otherwise idle machine)
"""
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time

os.environ["BLOOD_AUDIO_NO_LOG"] = "1"
ROOT = Path(__file__).resolve().parent.parent
PROGRAM, BANK = ROOT / "build" / "blood-audio", ROOT / "examples" / "lantern-hollow" / "lantern-hollow.json"


def run(*args):
    """Seconds and peak megabytes of one whole process."""
    start = time.perf_counter()
    p = subprocess.Popen([PROGRAM, *map(str, args)], stdout=subprocess.PIPE)
    out = p.stdout.read()
    p.stdout.close()
    _, status, use = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    assert p.returncode == 0, out
    return time.perf_counter() - start, use.ru_maxrss / 1024


def main():
    rows = [("Program", f"{PROGRAM.stat().st_size / 1e6:.1f} MB")]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        for what, args in [
            ("`validate`, one footstep with 5 takes", ("validate", BANK, "--id", "step")),
            ("`validate`, one laser bolt with 3 takes", ("validate", BANK, "--id", "bolt")),
            ("`render`, the 8-bar theme (15.2 s, 8 tracks)", ("render", BANK, "--id", "theme", "--out", out / "theme.wav")),
            ("`render`, the whole project (16 files)", ("render", BANK, "--out", out / "all")),
            ("`qa`, the theme as a .wav", ("qa", out / "theme.wav", "--loop")),
            ("`visualize`, the footsteps", ("visualize", BANK, "--id", "step", "--out", out / "a.png")),
            ("`visualize`, the theme", ("visualize", BANK, "--id", "theme", "--out", out / "b.png")),
            ("`export`, the whole project", ("export", BANK, "--out", out / "web")),
        ]:
            took = [run(*args) for _ in range(3)]
            rows.append((what, f"{median(t[0] for t in took) * 1e3:.0f} ms, {max(t[1] for t in took):.0f} MB peak"))
    with subprocess.Popen([PROGRAM, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
        took = []
        for i in range(12):
            change = {"do": "layer", "of": "step", "id": "heel", "hz": 150 + i}
            start = time.perf_counter()
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": "edit", "arguments": {"file": str(BANK), "dry": True, "changes": [change]}}}) + "\n")
            p.stdin.flush()
            assert not json.loads(p.stdout.readline())["result"].get("isError")
            took.append(time.perf_counter() - start)
        rows.append(("`edit` of a footstep in a running MCP session, 5 takes before and after", f"{median(took[2:]) * 1e3:.0f} ms"))
        p.stdin.close()
    print("| What | Median |\n|---|---|")
    for row in rows:
        print("| {} | {} |".format(*row))


if __name__ == "__main__":
    main()
