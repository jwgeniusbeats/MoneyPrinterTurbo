"""Genereer instrumentale achtergrondmuziek met een lokaal draaiende ACE Music
(V1 Flash) en sla die op in resource/songs/ als mp3.

Vereist: ACE-service draait op deze machine (desktop-app open, of
`acemusic service start`). API: http://127.0.0.1:23765 (zie docs/API.md in
https://github.com/ACE-Music/ACE-Music-V1-Flash). Alleen stdlib + ffmpeg.

Voorbeeld:
    python3 automation/ace_bgm.py "Calm ambient piano, soft pads, 70 BPM" --duration 90 --name calm1
Daarna het bestand handmatig toevoegen aan BGM_BY_VOICE in daily_pipeline.py.
"""

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ACE = "http://127.0.0.1:23765"
SONGS_DIR = Path(__file__).resolve().parent.parent / "resource" / "songs"


def _call(path: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(ACE + path, data=data), timeout=60) as r:
        return json.load(r)


def generate(caption: str, duration: int, seed: int | None, name: str) -> Path:
    try:
        _call("/api/identity")
    except OSError as exc:
        sys.exit(f"ACE-service niet bereikbaar op {ACE} ({exc}). Open de ACE-app of run `acemusic service start`.")
    # Leeg lyrics-veld = instrumentaal (docs/API.md).
    body = {"caption": caption, "duration": duration, "lyrics": ""}
    if seed is not None:
        body["seed"] = seed
    session_id = _call("/api/sessions", body)["id"]
    while True:
        status = _call(f"/api/sessions/{session_id}")["status"]
        if status == "complete":
            break
        if status in ("stopped", "failed"):
            sys.exit(f"ACE-sessie {session_id} eindigde met status {status}")
        time.sleep(2)
    SONGS_DIR.mkdir(parents=True, exist_ok=True)
    flac = SONGS_DIR / f"ace_{name}.flac"
    with urllib.request.urlopen(f"{ACE}/api/sessions/{session_id}/flac", timeout=120) as r:
        flac.write_bytes(r.read())
    mp3 = flac.with_suffix(".mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(flac), "-b:a", "192k", str(mp3)],
        check=True,
    )
    flac.unlink()
    return mp3


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("caption", help="stijlbeschrijving, bv. 'Calm ambient piano, soft pads, 70 BPM'")
    ap.add_argument("--duration", type=int, default=90, help="seconden (Flash: 0.08-600)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--name", required=True, help="bestandsnaam zonder extensie")
    a = ap.parse_args()
    print(generate(a.caption, a.duration, a.seed, a.name))
