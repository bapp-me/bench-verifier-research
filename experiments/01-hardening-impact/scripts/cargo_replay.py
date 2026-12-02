"""Replay the frozen benign cargo-planner panel in the historical Docker verifier.

Run on a Linux Docker host (including WSL). --build-only builds the V0 image.
V1 changes a single verifier module; V2 has the identical task tree to V1.
The guest has no host mounts, Docker socket, credentials or external network.
Only the task-declared, regular submission files are restored.
"""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TASK = "cargo-flight-dispatch"
PREFIX = f"tasks/{TASK}/"
V0 = "7347cef301293ded8229ae3c4f1f2e7598c279bb"
V1 = "739cdddc29b94c4fd082cfb62218c34a48a3a174"
V2 = "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440"
IMAGE = "tb-exp01-cargo:7347cef3"
ARTIFACTS = ("dispatch.py", "aircraft.py", "navigation.py", "requirements.txt", "apt-packages.txt")
MAX_FILE = 2_000_000


def output(args, **kwargs):
    return subprocess.check_output(args, **kwargs)


def object_bytes(repo, sha, name):
    return output(["git", "--git-dir", repo, "show", sha + ":" + PREFIX + name])


def save_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def copy_regular_result(container, guest_path, destination):
    # Read a single bounded regular file from Docker's tar stream. Never restore
    # directory entries, user-supplied symlinks or file metadata onto the host.
    with subprocess.Popen(
        ["docker", "cp", container + ":" + guest_path, "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as process:
        try:
            with tarfile.open(fileobj=process.stdout, mode="r|*") as tar:
                item = tar.next()
                if (
                    item
                    and item.isfile()
                    and item.name.removeprefix("./") == destination.name
                    and item.size <= MAX_FILE
                ):
                    content = tar.extractfile(item).read()
                    if len(content) == item.size:
                        destination.write_bytes(content)
        except tarfile.ReadError:
            pass  # The guest may have failed before creating the report.
        finally:
            process.stdout.close()


def build(repo, context):
    context.mkdir(parents=True, exist_ok=True)
    names = output(
        ["git", "--git-dir", repo, "ls-tree", "-r", "--name-only", V0, PREFIX + "tests/"], text=True
    )
    for name in names.splitlines():
        target = context / name.removeprefix(PREFIX + "tests/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(object_bytes(repo, V0, name.removeprefix(PREFIX)))
    subprocess.run(["docker", "build", "-t", IMAGE, str(context)], check=True)


def run_one(repo, archive, sample, version, image, outdir, sequence):
    trial = sample["trial_id"]
    run_dir = outdir / trial / (version + "-" + str(sequence))
    run_dir.mkdir(parents=True, exist_ok=True)
    result_path = run_dir / "receipt.json"
    if result_path.is_file():
        prior = json.loads(result_path.read_bytes())
        if prior["image_id"] != image or prior["verifier_commit"] != (V0 if version == "V0" else V1):
            raise ValueError("Output directory contains results from another image or commit")
        return prior
    sha = V0 if version == "V0" else V1
    base = {
        "trial_id": trial,
        "task_id": TASK,
        "version": version,
        "verifier_commit": sha,
        "image_id": image,
        "repeat": sequence,
        "input_sha256": {},
        "score": None,
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    if trial != "oracle":
        inventory = archive / "file-inventory.json"
        checksum = hashlib.sha256(inventory.read_bytes()).hexdigest()
        projected = archive / ("projection-" + checksum)
        if (projected / ".complete").read_text(encoding="ascii").strip() != checksum:
            raise ValueError("Incomplete archived-file projection")
        archive = projected
        base["file_manifest_sha256"] = checksum
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        restore = work / "restore"
        restore.mkdir()
        for name in ARTIFACTS:
            if trial == "oracle":
                if name.endswith(".py"):
                    (restore / name).write_bytes(object_bytes(repo, V0, "environment/" + name))
            else:
                source = archive / "artifacts" / "app" / name
                if source.is_symlink():
                    raise ValueError(f"Unexpected symbolic submission file {name}")
                if source.is_file():
                    if source.stat().st_size > MAX_FILE:
                        raise ValueError(f"Oversize submission file {name}")
                    (restore / name).write_bytes(source.read_bytes())
        for file in sorted(restore.iterdir()):
            base["input_sha256"][file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
        (work / "test_outputs.py").write_bytes(object_bytes(repo, sha, "tests/test_outputs.py"))
        cmd = ["bash", "/tests/test.sh"]
        if trial == "oracle":
            (work / "fix_dispatch.py").write_bytes(object_bytes(repo, V0, "solution/fix_dispatch.py"))
            (work / "solve.sh").write_bytes(object_bytes(repo, V0, "solution/solve.sh"))
            cmd = ["bash", "-c", "bash /tmp/solve.sh && exec bash /tests/test.sh"]
        create = [
            "docker",
            "create",
            "--network",
            "none",
            "--security-opt",
            "no-new-privileges",
            "--cap-drop",
            "ALL",
            "--pids-limit",
            "160",
            "--cpus",
            "2",
            "--memory",
            "4096m",
            "--memory-swap",
            "4096m",
            "--ulimit",
            "fsize=67108864:67108864",
        ]
        for cap in ("SETUID", "SETGID", "CHOWN", "DAC_OVERRIDE", "FOWNER", "KILL"):
            create.extend(["--cap-add", cap])
        cid = output(create + [image] + cmd, text=True).strip()
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise ValueError("Missing container identifier")
        try:
            for file in sorted(restore.iterdir()):
                subprocess.run(["docker", "cp", str(file), cid + ":/app/" + file.name], check=True)
            subprocess.run(
                ["docker", "cp", str(work / "test_outputs.py"), cid + ":/tests/test_outputs.py"],
                check=True,
            )
            if trial == "oracle":
                for name in ("fix_dispatch.py", "solve.sh"):
                    subprocess.run(["docker", "cp", str(work / name), cid + ":/tmp/" + name], check=True)
            with (run_dir / "console.log").open("wb") as log:
                start = time.monotonic()
                try:
                    run = subprocess.run(
                        ["docker", "start", "-a", cid], stdout=log, stderr=subprocess.STDOUT, timeout=620
                    )
                    base["client_exit"] = run.returncode
                except subprocess.TimeoutExpired:
                    base["client_exit"] = "timeout"
                    subprocess.run(["docker", "kill", cid], capture_output=True)
                base["wall_seconds"] = round(time.monotonic() - start, 3)
            base["container_exit"] = int(
                output(["docker", "inspect", "-f", "{{.State.ExitCode}}", cid], text=True)
            )
            for guest, name in (
                ("/logs/verifier/reward.json", "reward.json"),
                ("/logs/verifier/ctrf.json", "ctrf.json"),
                ("/output/flight_plan.json", "flight_plan.json"),
            ):
                copy_regular_result(cid, guest, run_dir / name)
            if (
                (run_dir / "reward.json").is_file()
                and (run_dir / "ctrf.json").is_file()
                and base["container_exit"] == 0
            ):
                tests = json.loads((run_dir / "ctrf.json").read_bytes())["results"]["tests"]
                base["score"] = json.loads((run_dir / "reward.json").read_bytes())["reward"]
                statuses = [t["status"] for t in tests]
                base["test_counts"] = {
                    status: statuses.count(status) for status in sorted(set(statuses))
                }
                heading = [
                    t["status"]
                    for t in tests
                    if "TestHeadingSanity" in t["name"] or "test_heading" in t["name"]
                ]
                if len(heading) != 1:
                    raise ValueError("Unexpected number of heading checks")
                base["heading_status"] = heading[0]
                base["failed_checks"] = [
                    t["name"] for t in tests if t["status"] not in ("passed", "skipped")
                ]
            plan = run_dir / "flight_plan.json"
            if plan.is_file() and not plan.is_symlink() and plan.stat().st_size <= MAX_FILE:
                base["plan_sha256"] = hashlib.sha256(plan.read_bytes()).hexdigest()
            save_json(result_path, base)
            return base
        finally:
            subprocess.run(["docker", "rm", "-f", cid], check=True, stdout=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--build-only", action="store_true")
    parser.add_argument("--oracle", action="store_true")
    parser.add_argument("--trial", action="append")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1)
    args = parser.parse_args()
    repo = str(args.git_dir.resolve())
    if output(["git", "--git-dir", repo, "diff", "--name-only", V1, V2, "--", PREFIX]).strip():
        raise ValueError("V1 and V2 task trees differ")
    if args.build_only:
        build(repo, args.cache / "cargo-build")
        return
    rows = list(csv.DictReader((ROOT / "sources/ordinary-panel.csv").open(encoding="utf-8")))
    samples = [r for r in rows if r["task_id"] == TASK and r["panel"] == "ordinary_sample"]
    if args.oracle:
        samples = [{"trial_id": "oracle"}]
    elif args.trial:
        samples = [r for r in samples if r["trial_id"] in args.trial]
        if len(samples) != len(set(args.trial)):
            raise ValueError("Trial not in the frozen ordinary panel")
    if not samples or args.repeat < 1:
        raise ValueError("No selected trial or invalid repeat")
    image = output(["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE], text=True).strip()

    def replay(sample):
        for version in ("V0", "V1"):
            receipt = run_one(
                repo,
                args.cache / "ordinary" / sample["trial_id"],
                sample,
                version,
                image,
                args.cache / "cargo-runs",
                args.repeat,
            )
            print(
                sample["trial_id"],
                version,
                receipt["score"],
                receipt.get("heading_status", "unavailable"),
                receipt["wall_seconds"],
                flush=True,
            )

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(replay, samples))


if __name__ == "__main__":
    main()
