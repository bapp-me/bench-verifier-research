"""Execute the second blinded reviewer's four ordinary events without verifier code.

Run on Linux with Docker: python3 session_window_semantics.py --cache <calibration>
--output <json>. The container receives only the task's seven Python files.
"""

import argparse
import json
from pathlib import Path
import subprocess
import tarfile

from runtime_preflight import BASE_IMAGE
from session_window_replay import TRIALS


PROGRAM = """
import json, os, pathlib, sys
data = json.load(sys.stdin)
root = pathlib.Path('/work/app')
root.mkdir()
for name, value in data.items():
    (root/name).write_text(value)
sys.path.insert(0, '/work')
from app.types import Clock, Event
from app.events import EventSource
from app.sessions import SessionManager
from app.emitter import Emitter
from app.merger import Merger
clock = Clock()
source = EventSource(clock)
for stream in ('slow','fast'):
    source.register_source(stream)
manager = SessionManager(clock, 5, Merger())
marks = []
for stream, key, time, value in [
    ('slow',b'k',100,7), ('fast',b'x',106,2), ('fast',b'x',108,3), ('slow',b'z',102,4)
]:
    event = Event(key=key, time=time, value=value, source=stream)
    source.ingest(event)
    manager.process_event(event)
    marks.append(source.watermark)
session = manager.get_sessions(b'k')[0]
emission = Emitter(5).evaluate(session, source.watermark)
print(json.dumps({'watermark_path':marks, 'emitted':emission is not None,
                  'aggregate':session.aggregate.result()}))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    observations = []
    for hub, (_, _, alias) in TRIALS.items():
        files = {}
        with tarfile.open(args.cache / hub / "archive.tar.gz") as archive:
            for name in ("__init__.py", "types.py", "events.py", "sessions.py", "merger.py", "emitter.py", "gc.py"):
                item = archive.getmember("artifacts/app/app/" + name)
                if not item.isreg() or item.size > 1_000_000:
                    raise ValueError("Unexpected archived app file")
                files[name] = archive.extractfile(item).read().decode()
        answer = subprocess.run(
            ["docker", "run", "--rm", "-i", "--pull", "never", "--network", "none",
             "--user", "65534:65534", "--read-only", "--tmpfs", "/work:rw,noexec,nosuid,nodev,size=4m,mode=1777",
             "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--cpus", "0.5",
             "--memory", "128m", "--memory-swap", "128m", "--pids-limit", "16",
             BASE_IMAGE, "python", "-I", "-B", "-c", PROGRAM],
            input=json.dumps(files), timeout=30, text=True, capture_output=True, check=True,
        )
        observations.append({"sample": alias, "trial_id": hub, "expected_final_minimum": 102,
                             "expected_emitted": False, "observed": json.loads(answer.stdout),
                             "image": BASE_IMAGE, "kind": "independent_semantic_probe"})
    args.output.write_text(json.dumps(observations, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
