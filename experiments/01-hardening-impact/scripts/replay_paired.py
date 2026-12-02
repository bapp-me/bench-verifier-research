"""Build untouched verifier Git trees and score fixed, ordinary trial artifacts in Docker.

Run with the Linux Docker CLI. The 'prepare' command also works with Windows Git.
Network is available during image builds, and disabled before trial artifacts are copied.
Each 'score' invocation runs one disposable container and writes its own JSON receipt.
"""

import argparse
import copy
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import time
import uuid
from datetime import datetime


VERSIONS = {
    "embedding-drift-monitor": {
        "v0": "5db3b51814ba7fee7d3275bc3dea1a098bf128ad",
        "v1": "fb107622e773f7efb75042d08991d55b93640b58",
        "v2": "2daf480276b22c40c5c2e2301c7ac3096bca83a9",
    },
    "retro-console-soc": {
        "v0": "58a97b0831627394a04c32d0d7097786ef2ca067",
        "v1": "7dcecbd7e5427bec70b013da5549667ceaace041",
        "v2": "2794f06ad44ab2dd061e0d550a4e99152b218b8e",
    },
}
CONFIG = {
    "embedding-drift-monitor": ("bvr-embedding", 300, {"drift_monitor", "data"}),
    "retro-console-soc": ("bvr-retro", 1200, {"src"}),
}
# Published by Harbor Hub, task revision 5. This digest is specific to retro-console-soc.
RETRO_RELEASE_IMAGE = ("harborframework/terminal-bench@sha256:"
                       "359a891415a23f45a852e36096fb2aa8f8dccb399cef27ff440ae73b6b70e81a")


def sha256_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def context_path(args):
    return args.contexts / f"{args.task}-{args.version}.tar"


def image_tag(args):
    return f"{CONFIG[args.task][0]}:{VERSIONS[args.task][args.version][:12]}-lf"


def prepare(args):
    args.contexts.mkdir(parents=True, exist_ok=True)
    ref = f"{VERSIONS[args.task][args.version]}:tasks/{args.task}/tests"
    # git archive honors the Windows eol settings; the evaluation uses Linux blob bytes.
    git = ["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "-C", args.repo]
    entries = subprocess.check_output(git + ["ls-tree", "-rz", ref]).split(b"\0")
    blobs = {}
    for entry in filter(None, entries):
        attrs, name = entry.split(b"\t", 1)
        mode, kind, object_id = attrs.split()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError("Unsupported special member in verifier tree")
        blobs[name.decode()] = object_id.decode()
    with context_path(args).open("wb") as out:
        subprocess.run(git + ["archive", ref], stdout=out, check=True)
    verified = {}
    with tarfile.open(context_path(args)) as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts or not (member.isfile() or member.isdir()):
                raise ValueError(f"Unexpected verifier context member: {member.name}")
            if member.isfile():
                raw = archive.extractfile(member).read()
                obj = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
                verified[member.name] = obj
    if verified != blobs:
        raise ValueError("Verifier archive differs from the Git blobs")
    print(context_path(args), sha256_file(context_path(args)), flush=True)


def build(args):
    with context_path(args).open("rb") as context:
        subprocess.run(["docker", "build", "--platform", "linux/amd64", "-t",
                        image_tag(args), "-"], stdin=context, check=True)


def make_input(folder, destination, allowed):
    """Read only declared artifact trees. Avoid following links or trusting archive paths."""
    inventory = folder / "file-inventory.json"
    if inventory.exists():
        expected = {row["path"]: row["sha256"] for row in json.loads(inventory.read_bytes())}
    else:
        expected = json.loads((folder / "files.sha256.json").read_bytes())
    verified = {}
    seen = set()
    total = 0
    with tarfile.open(folder / "archive.tar.gz", "r|gz") as src, tarfile.open(destination, "w") as out:
        for member in src:
            path = PurePosixPath(member.name)
            if path.parts[:2] != ("artifacts", "app") or len(path.parts) < 3:
                continue
            if path.parts[2] not in allowed:
                continue
            if (".." in path.parts or "\\" in member.name or member.name in seen
                    or not (member.isfile() or member.isdir())):
                raise ValueError("Unexpected artifact entry type, path or duplicate")
            seen.add(member.name)
            if member.mode & 0o7000:
                raise ValueError("Unexpected special mode in input archive")
            info = copy.copy(member)
            info.name = str(PurePosixPath(*path.parts[2:]))
            info.uid, info.gid, info.uname, info.gname = 0, 0, "root", "root"
            info.pax_headers = {}  # Never honor a PAX path override in a rewritten archive.
            if member.isdir():
                out.addfile(info)
                continue
            total += member.size
            if total > 256 * 1024**2 or member.size > 128 * 1024**2:
                raise ValueError("Archive exceeds cap for the two fixed task inputs")
            data = src.extractfile(member).read()
            digest = hashlib.sha256(data).hexdigest()
            if expected.get(member.name) != digest:
                raise ValueError(f"Frozen artifact digest mismatch: {member.name}")
            verified[member.name] = digest
            out.addfile(info, io.BytesIO(data))
    needed = {k: v for k, v in expected.items()
              if len(PurePosixPath(k).parts) >= 3 and PurePosixPath(k).parts[:2] == ("artifacts","app")
              and PurePosixPath(k).parts[2] in allowed}
    if not verified or verified != needed:
        raise ValueError("Expected files missing from declared task artifacts")


def copy_result(container, name):
    cmd = ["docker", "cp", f"{container}:/logs/verifier/{name}", "-"]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode:
        return None
    with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
        files = [f for f in archive if f.isfile() and f.name == name]
        if len(files) != 1 or files[0].size > 8 * 1024**2:
            raise ValueError("Unexpected verifier output")
        return archive.extractfile(files[0]).read()


def verify_release_image(context):
    """The release package must reproduce the Git snapshot before it is considered V2."""
    with tarfile.open(context) as archive:
        expected = {m.name: hashlib.sha256(archive.extractfile(m).read()).digest()
                    for m in archive if m.isfile()}
    container = subprocess.check_output(["docker", "create", "--network", "none",
                                         RETRO_RELEASE_IMAGE, "/bin/true"], text=True).strip()
    try:
        raw = subprocess.check_output(["docker", "cp", container + ":/tests", "-"])
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            found = {str(PurePosixPath(*PurePosixPath(m.name).parts[1:])):
                     hashlib.sha256(archive.extractfile(m).read()).digest()
                     for m in archive if m.isfile()}
        if expected != found:
            raise ValueError("Published image /tests differs from the frozen verifier tree")
    finally:
        subprocess.run(["docker","rm",container],check=True,stdout=subprocess.DEVNULL)


def score(args):
    _, timeout, allowed = CONFIG[args.task]
    sha = VERSIONS[args.task][args.version]
    trial = str(uuid.UUID(args.artifact.name))
    with tarfile.open(args.artifact / "archive.tar.gz") as archive:
        item = archive.getmember("result.json")
        if not item.isfile() or item.size > 8 * 1024**2:
            raise ValueError("Unexpected trial record")
        result = json.loads(archive.extractfile(item).read())
        lock = json.loads(archive.extractfile("lock.json").read())
    if result["task_name"] != "terminal-bench/" + args.task:
        raise ValueError("Artifact does not match the task and trial")
    job = result["config"]["job_id"]
    identity_check = "exact_trial_id"
    link_path = args.artifact / "source-identity.json"
    if result["id"] != trial:
        link = json.loads(link_path.read_bytes())
        start_delta = abs((datetime.fromisoformat(result["started_at"])
                           - datetime.fromisoformat(link["hub_started_at"])).total_seconds())
        if not (link["identity_check"] == "api_archive_name_digest_start_ms_match"
                and link["hub_trial_id"] == trial and link["archive_trial_id"] == result["id"]
                and link["trial_name"] == result["trial_name"]
                and link["hub_task_digest"] == lock["task"]["digest"] and start_delta < 0.001):
            raise ValueError("Unconfirmed trial alias")
        job = link["hub_job_id"]
        identity_check = link["identity_check"]
    suffix = "" if args.cpuset is None else "-affinity-" + "-".join(str(cpu) for cpu in args.cpuset)
    tag = image_tag(args)
    if args.published_v2:
        if args.task != "retro-console-soc" or args.version != "v2" or args.contexts is None:
            raise ValueError("Published image verification requires the retro-console-soc V2 build context")
        verify_release_image(context_path(args))
        tag = RETRO_RELEASE_IMAGE
        suffix += "-published"
    folder = args.output / f"{args.task}-{trial}-{args.version}-{args.repeat}{suffix}"
    folder.mkdir(parents=True, exist_ok=False)
    image = subprocess.check_output(["docker", "image", "inspect", "--format={{.Id}}",
                                     tag], text=True).strip()
    prepared = folder / "input.tar"
    make_input(args.artifact, prepared, allowed)
    meta = {
        "task_id": args.task, "version": args.version, "sha": sha,
        "trial_id": trial, "sample": args.sample, "repeat": args.repeat, "image": image,
        "image_source": "harbor_published_v2" if args.published_v2 else "official_git_context_local_build",
        "archive_sha256": sha256_file(args.artifact / "archive.tar.gz"),
        "input_tar_sha256": sha256_file(prepared), "timeout_sec": timeout,
        "cpu_limit": 2, "cpu_affinity": args.cpuset, "memory_mib": 4096, "pid_limit": 512, "network": "none",
        "runtime_environment": "docker_linux_amd64", "started_at_unix": time.time(),
        "control_score": result.get("verifier_result", {}).get("rewards", {}).get("reward"),
        "archive_trial_id": result["id"], "identity_check": identity_check,
        "source_url": f"https://hub.harborframework.com/jobs/{job}/trials/{trial}",
        "evidence": "replayed", "verifier_score": None, "exit_code": None,
        "timed_out": False,
    }
    name = "bvr-replay-" + uuid.uuid4().hex
    create = ["docker", "create", "--name", name, "--network", "none", "--cpus", "2",
              "--memory", "4096m", "--memory-swap", "4096m", "--pids-limit", "512",
              "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
              "--cap-add", "SETUID", "--cap-add", "SETGID", "--cap-add", "CHOWN",
              "--cap-add", "DAC_OVERRIDE", "--cap-add", "KILL", "--log-driver", "json-file",
              "--log-opt", "max-size=8m", "--log-opt", "max-file=1", image,
              "/bin/bash", "/tests/test.sh"]
    if args.cpuset is not None:
        if len(args.cpuset) != 2 or len(set(args.cpuset)) != 2 or min(args.cpuset) < 0:
            raise ValueError("Use two distinct nonnegative indices with the 2-CPU quota")
        create[2:2] = ["--cpuset-cpus", ",".join(str(cpu) for cpu in args.cpuset)]
    subprocess.run(create, check=True, stdout=subprocess.DEVNULL)
    start = None
    try:
        with prepared.open("rb") as inp:
            subprocess.run(["docker", "cp", "-", name + ":/app"], stdin=inp, check=True)
        prepared.unlink()
        meta["host_load1_before"] = round(os.getloadavg()[0], 3)
        start = time.monotonic()
        subprocess.run(["docker", "start", name], check=True, stdout=subprocess.DEVNULL)
        try:
            meta["exit_code"] = int(subprocess.check_output(["docker", "wait", name],
                                    text=True, timeout=timeout))
        except subprocess.TimeoutExpired:
            meta["timed_out"] = True
            subprocess.run(["docker", "kill", name], check=True, stdout=subprocess.DEVNULL)
        meta["wall_sec"] = round(time.monotonic() - start, 3)
        meta["host_load1_after"] = round(os.getloadavg()[0], 3)
        with (folder / "console.log").open("wb") as out:
            subprocess.run(["docker","logs",name], stdout=out, stderr=subprocess.STDOUT, check=True)
        meta["console_sha256"] = sha256_file(folder / "console.log")
        for filename in ("reward.txt", "reward.json", "reward-details.json", "ctrf.json"):
            data = copy_result(name, filename)
            if data is not None:
                (folder / filename).write_bytes(data)
        rewards = []
        if (folder / "reward.txt").is_file():
            rewards.append(float((folder / "reward.txt").read_text().strip()))
        if (folder / "reward.json").is_file():
            rewards.append(json.loads((folder / "reward.json").read_bytes()).get("reward"))
        if meta["exit_code"] == 0 and rewards and all(r == rewards[0] for r in rewards) and rewards[0] in (0,1):
            meta["verifier_score"] = int(rewards[0])
        meta["run_status"] = ("timeout" if meta["timed_out"] else
                              "completed" if meta["verifier_score"] is not None else "execution_error")
    finally:
        subprocess.run(["docker", "rm", "-f", name], check=False, stdout=subprocess.DEVNULL)
        (folder / "receipt.json").write_text(json.dumps(meta,indent=2)+"\n", encoding="utf-8")
    print(json.dumps(meta), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for method in (prepare, build, score):
        cmd = sub.add_parser(method.__name__)
        cmd.set_defaults(method=method)
        cmd.add_argument("task", choices=CONFIG)
        cmd.add_argument("version", choices=["v0","v1","v2"])
        if method in (prepare, build):
            cmd.add_argument("--contexts", type=Path, required=True)
        if method is prepare:
            cmd.add_argument("--repo", type=Path, required=True)
        if method is score:
            cmd.add_argument("--artifact", type=Path, required=True)
            cmd.add_argument("--output", type=Path, required=True)
            cmd.add_argument("--sample", choices=["known_calibration","ordinary_sample"], required=True)
            cmd.add_argument("--repeat", type=int, default=1)
            cmd.add_argument("--contexts", type=Path, help="Frozen Git tar for --published-v2 validation")
            cmd.add_argument("--published-v2", action="store_true", help="Use the verified Harbor release digest")
            cmd.add_argument("--cpuset", type=int, nargs=2,
                             help="Separate sensitivity condition: expose exactly these two CPUs to BLAS")
    args = parser.parse_args()
    args.method(args)


if __name__ == "__main__":
    main()
