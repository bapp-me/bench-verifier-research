"""Run one predeclared audit or reference batch on frozen task packets."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import getpass
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile


EXPERIMENT = Path(__file__).resolve().parents[1]
KEY_ENV = "SEMANTIC_EVAL_API_KEY"


def get_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--packets", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--phase", required=True, choices=("reference", "audit"))
    parser.add_argument("--reviewer", choices=("sol", "terra"), help="Select one reference reviewer")
    parser.add_argument("--codex", type=Path)
    parser.add_argument("--parallel", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--retry-http", type=int, action="append", default=[])
    parser.add_argument("--retry-timeout", action="store_true")
    parser.add_argument("--only", nargs="+", metavar="CASE_ID")
    return parser.parse_args()


def plan_jobs(plan, packets, phase, selected, reviewer=None):
    if reviewer and phase != "reference":
        raise ValueError("--reviewer only applies to the reference phase")
    jobs = []
    seen = set()
    for case in plan["cases"]:
        identifier = case["id"]
        if not re.fullmatch(r"case-[0-9a-f]{6,16}", identifier) or identifier in seen:
            raise ValueError(f"Invalid or duplicate opaque case id: {identifier}")
        seen.add(identifier)
        if selected and identifier not in selected:
            continue
        packet = (packets / case["packet"]).resolve(strict=True)
        if not packet.is_relative_to(packets):
            raise ValueError(f"Packet is outside the packet root for {identifier}")
        if not (packet / "instruction.txt").is_file():
            raise ValueError(f"Instruction is missing for {identifier}")
        actual_files = {}
        for file in packet.rglob("*"):
            if not file.is_file():
                continue
            if not file.resolve().is_relative_to(packet):
                raise ValueError(f"File is outside the packet for {identifier}")
            payload = file.read_bytes()
            actual_files[file.relative_to(packet).as_posix()] = {
                "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
            }
        if actual_files != case["file_receipts"]:
            raise ValueError(f"Packet has drifted since the plan was frozen: {identifier}")
        references = (reviewer,) if reviewer else ("terra", "sol")
        tags = references if phase == "reference" else tuple(case["conditions"])
        allowed = {"A", "B", "C", "D", "E", "D2"}
        if phase == "audit" and (set(tags) - allowed or len(set(tags)) != len(tags)):
            raise ValueError(f"Invalid or repeated arm for {identifier}")
        for tag in tags:
            jobs.append((identifier, packet, tag))
    if selected and set(selected) - seen:
        raise ValueError("Requested case IDs are missing from the plan")
    if not jobs:
        raise ValueError("No jobs were selected")
    random.Random(plan["seed"]).shuffle(jobs)
    return jobs


def run_job(args, job, env):
    identifier, packet, tag = job
    output = args.output / args.phase / identifier / tag
    output.mkdir(parents=True, exist_ok=True)

    def execute(role, condition, reviewer, filename, template, note=None):
        target = output / filename
        timeout = args.timeout
        if target.is_file():
            saved = json.loads(target.read_text(encoding="utf-8"))
            timeout = saved["invocation"]["timeout_seconds"]
        argv = [
            sys.executable, str(EXPERIMENT / "scripts" / "run_codex.py"),
            "--role", role, "--condition", condition, "--reviewer", reviewer,
            "--packet", str(packet), "--result", str(target), "--timeout", str(timeout),
            "--schema", str(EXPERIMENT / "prompts" / f"{template}.schema.json"),
            "--prompt", str(EXPERIMENT / "prompts" / f"{template}.md"),
        ]
        if args.codex:
            argv.extend(("--codex", str(args.codex)))
        if note:
            argv.extend(("--note", str(note)))
        for status in args.retry_http:
            argv.extend(("--retry-http", str(status)))
        if args.retry_timeout:
            argv.append("--retry-timeout")
        child = subprocess.run(argv, env=env, check=False)
        if child.returncode:
            raise RuntimeError(f"{identifier} {tag} {filename}: runner exit {child.returncode}")
        return json.loads(target.read_text(encoding="utf-8"))["output"]

    if args.phase == "reference":
        first = execute("reference", "B", tag, "public.json", "interpret")
        condition, reviewer, role = "D", tag, "reference"
    elif tag in ("E", "D2"):
        first = execute("interpret", tag, "sol", "first.json", "interpret")
        condition, reviewer, role = tag, "sol", "audit"
    else:
        first = None
        condition, reviewer, role = tag, "sol", "audit"

    if first is None:
        execute(role, condition, reviewer, "final.json", "audit")
    else:
        with tempfile.TemporaryDirectory(prefix="semantic-note-") as directory:
            note = Path(directory) / "note.json"
            note.write_text(json.dumps(first, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            execute(role, condition, reviewer, "final.json", "audit", note)
    return identifier, tag


def main():
    args = get_args()
    if args.codex:
        args.codex = args.codex.resolve(strict=True)
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    jobs = plan_jobs(plan, args.packets.resolve(strict=True), args.phase, args.only, args.reviewer)
    key = os.environ.get(KEY_ENV) or getpass.getpass("Experiment API key (hidden): ").strip()
    if not key:
        raise SystemExit("Experiment API key is empty")
    env = {**os.environ, KEY_ENV: key}
    failures = 0
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        submitted = {pool.submit(run_job, args, job, env): job for job in jobs}
        for future in as_completed(submitted):
            try:
                identifier, tag = future.result()
                print(f"OK {args.phase} {identifier} {tag}", flush=True)
            except (OSError, ValueError, RuntimeError) as error:
                failures += 1
                print(f"FAILED {args.phase} {str(error).replace(key, '[redacted]')}",
                      file=sys.stderr, flush=True)
    print(f"{args.phase}: {len(jobs) - failures}/{len(jobs)} completed", flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
