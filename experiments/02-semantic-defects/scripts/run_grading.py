"""Grade exported audits one at a time without access to their condition mapping."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import getpass
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
KEY = "SEMANTIC_EVAL_API_KEY"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--parallel", type=int, choices=range(1, 5), default=4)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--retry-http", type=int, action="append", default=[])
    parser.add_argument("--retry-timeout", action="store_true")
    args = parser.parse_args()
    packets = sorted(path for path in args.blind.iterdir() if (path / "instruction.txt").is_file())
    if not packets:
        parser.error("No blind grading packets were found")
    key = os.environ.get(KEY) or getpass.getpass("Sol key (hidden): ").strip()
    if not key:
        parser.error("The Sol key is empty")
    env = {**os.environ, KEY: key}
    args.output.mkdir(parents=True, exist_ok=True)
    common = [
        sys.executable, "-B", str(ROOT / "scripts" / "run_codex.py"),
        "--role", "audit", "--condition", "A", "--reviewer", "sol",
        "--schema", str(ROOT / "prompts" / "grade.schema.json"),
        "--prompt", str(ROOT / "prompts" / "grade.md"),
        "--timeout", str(args.timeout),
    ]
    for status in args.retry_http:
        common.extend(("--retry-http", str(status)))
    if args.retry_timeout:
        common.append("--retry-timeout")

    def grade(packet):
        command = common + ["--packet", str(packet), "--result", str(args.output / f"{packet.name}.json")]
        return subprocess.run(command, env=env, check=False).returncode

    failures = 0
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        work = {pool.submit(grade, packet): packet.name for packet in packets}
        for result in as_completed(work):
            code = result.result()
            failures += bool(code)
            print(f"{'FAILED' if code else 'OK'} grade {work[result]}", flush=True)
    print(f"grade: {len(packets) - failures}/{len(packets)} completed", flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
