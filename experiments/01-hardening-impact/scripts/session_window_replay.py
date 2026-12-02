"""Score two published ordinary calibration trials with the unchanged upstream verifier.

On a Linux Docker host, pass --repo (an upstream Git clone), --cache (containing
<trial>/archive.tar.gz, result.json, files.sha256.json) and --work for local-only
contexts/receipts. Specify prepare, build, or replay. Summarize with 'summarize
--evidence [directory]'. Container execution is offline and uses no host mounts.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace
import uuid

import replay_paired as paired


TASK = "session-window-debug"
V = {
    "v0": "93b2dc579e04b7ac2cc46c90830ffd665966db29",
    "v1": "fe49f7094fbd179911d4b3701c37efada7d05cea",
    "v2": "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440",
}
# These published Harbor imports have both a current Hub ID and an original
# archive result ID. Keep both and let the shared runner verify the original.
TRIALS = {
    "12ddec39-5591-579b-bc6f-1d39e8115c42": ("dae7c08f-f46b-45b5-a171-02c9df2d9e7d", "542367e9-c4ae-5255-ab76-4c9045749e8e", "S-41"),
    "2dfd40bf-f20e-5dcd-aff1-6b6f3bfd77ad": ("7aa906e4-f413-4199-80bc-63a20ab3ddb6", "67472e26-b1ec-5f01-9cd8-85e1188af1c8", "S-17"),
}


def control(repo, version, fixture, output):
    """The upstream Oracle copies three release-owned files over the initial app."""
    sha = V[version]
    app_path = f"tasks/{TASK}/environment/app/"
    git = ["git", "-c", f"safe.directory={repo.resolve().as_posix()}", "-C", repo]
    files = subprocess.check_output(git + ["ls-tree", "-r", "--name-only", sha, "--", app_path],
                                    text=True).splitlines()
    name = "sw-control-" + uuid.uuid4().hex
    image = paired.image_tag(SimpleNamespace(task=TASK, version=version))
    receipt = {"task_id": TASK, "version": version, "sha": sha, "fixture": fixture, "image": image}
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / "app"
        app.mkdir()
        for name_in_git in files:
            base = Path(name_in_git).name
            source = name_in_git
            if fixture == "oracle" and base in ("events.py", "merger.py", "gc.py"):
                source = f"tasks/{TASK}/solution/files/{base}"
            (app / base).write_bytes(subprocess.check_output(git + ["show", sha + ":" + source]))
        subprocess.run(["docker", "create", "--name", name, "--network", "none", "--cpus", "2",
                        "--memory", "4096m", "--pids-limit", "512", "--cap-drop", "ALL",
                        "--cap-add", "SETUID", "--cap-add", "SETGID", "--cap-add", "CHOWN",
                        "--cap-add", "DAC_OVERRIDE", "--cap-add", "KILL",
                        "--security-opt", "no-new-privileges", image, "/bin/bash", "/tests/test.sh"],
                       check=True, stdout=subprocess.DEVNULL)
        try:
            subprocess.run(["docker", "cp", str(app) + "/.", name + ":/app/app"], check=True)
            subprocess.run(["docker", "start", name], check=True, stdout=subprocess.DEVNULL)
            receipt["exit_code"] = int(subprocess.check_output(["docker", "wait", name], timeout=300, text=True))
            score = paired.copy_result(name, "reward.txt")
            tests = paired.copy_result(name, "ctrf.json")
            receipt["score"] = int(float(score)) if score and not receipt["exit_code"] else None
            receipt["summary"] = json.loads(tests)["results"]["summary"] if tests else {}
            console = subprocess.check_output(["docker", "logs", name], stderr=subprocess.STDOUT)
            output.with_suffix(".log").write_bytes(console)
            receipt["output_log_sha256"] = hashlib.sha256(console).hexdigest()
        finally:
            subprocess.run(["docker", "rm", "-f", name], check=False, stdout=subprocess.DEVNULL)
    output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    if receipt["score"] != int(fixture == "oracle"):
        raise RuntimeError(f"Control {fixture} at {version} returned {receipt['score']}")


def summarize(work, evidence):
    rows, details = [], []
    for path in sorted((work / "runs").glob("*/receipt.json")):
        rec = json.loads(path.read_bytes())
        hub_id = rec["trial_id"]
        if rec["task_id"] != TASK or hub_id not in TRIALS:
            continue
        old, job, alias = TRIALS[hub_id]
        row = {key: rec.get(key) for key in (
            "task_id", "trial_id", "version", "sha", "sample", "repeat", "image",
            "archive_sha256", "input_tar_sha256", "control_score", "verifier_score", "exit_code",
            "run_status", "wall_sec", "console_sha256", "source_url")}
        row["original_archive_trial_id"] = old
        row["trial_id"] = hub_id
        row["blind_sample_id"] = alias
        row["unit_id"] = "pr2455-integration"
        row["evidence"] = "locally_replayed"
        row["source_url"] = f"https://hub.harborframework.com/jobs/{job}/trials/{hub_id}"
        ctrf = path.with_name("ctrf.json")
        if ctrf.exists():
            tests = json.loads(ctrf.read_bytes())["results"]["tests"]
            for test in tests:
                details.append({k: row[k] for k in ("unit_id", "task_id", "trial_id", "version", "sha", "repeat", "source_url")}
                               | {"test_name": test["name"], "status": test["status"]})
        rows.append(row)
    if not rows or not details:
        raise RuntimeError("No completed receipts to summarize")
    evidence.mkdir(exist_ok=True, parents=True)
    for filename, data in (("session_window_local_runs.csv", rows), ("session_window_checks.csv", details)):
        with (evidence / filename).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=data[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    controls = [json.loads(p.read_bytes()) for p in sorted((work / "controls").glob("*.json"))]
    (evidence / "session_window_controls.json").write_text(json.dumps(controls, indent=2) + "\n", encoding="utf-8")
    contexts = []
    for version, sha in V.items():
        tar = work / "contexts" / f"{TASK}-{version}.tar"
        if not tar.exists():
            continue
        members = []
        with tarfile.open(tar) as tf:
            for entry in tf:
                if entry.isfile():
                    raw = tf.extractfile(entry).read()
                    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
                    members.append({"path": entry.name, "git_blob": blob})
        contexts.append({"version": version, "commit": sha, "tree_url":
                         f"https://github.com/harbor-framework/terminal-bench/tree/{sha}/tasks/{TASK}/tests",
                         "tar_sha256": paired.sha256_file(tar), "verified_files": members})
    (evidence / "session_window_contexts.json").write_text(json.dumps(contexts, indent=2) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["prepare", "build", "replay", "summarize"])
    p.add_argument("--versions", nargs="+", choices=V, default=list(V))
    p.add_argument("--repo", type=Path)
    p.add_argument("--cache", type=Path)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--evidence", type=Path)
    args = p.parse_args()
    paired.VERSIONS[TASK] = V
    paired.CONFIG[TASK] = ("bvr-session", 300, {"app"})
    if args.stage == "summarize":
        summarize(args.work, args.evidence)
        return
    for version in args.versions:
        opts = SimpleNamespace(task=TASK, version=version, repo=args.repo, cpuset=None, contexts=args.work / "contexts")
        if args.stage in ("prepare", "build"):
            getattr(paired, args.stage)(opts)
            continue
        controls = args.work / "controls"
        controls.mkdir(exist_ok=True, parents=True)
        for fixture in ("oracle", "noop"):
            out = controls / f"{version}-{fixture}.json"
            if not out.exists() or json.loads(out.read_bytes())["score"] != int(fixture == "oracle"):
                control(args.repo, version, fixture, out)
        for hub_id in TRIALS:
            opts.artifact = args.cache / hub_id
            for repeat in range(1, 4):
                opts.output = args.work / "runs"
                opts.repeat = repeat
                opts.sample = "known_calibration"
                path = opts.output / f"{TASK}-{hub_id}-{version}-{repeat}" / "receipt.json"
                if path.exists():
                    if json.loads(path.read_bytes()).get("run_status") != "completed":
                        raise RuntimeError(f"A prior incomplete receipt needs review: {path}")
                    continue
                paired.score(opts)


if __name__ == "__main__":
    main()
