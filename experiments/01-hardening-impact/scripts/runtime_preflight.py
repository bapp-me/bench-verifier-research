"""Check the Windows/WSL2 replay runtime without fetching an image or a trial.

Example from the experiment directory:
    python scripts/runtime_preflight.py --allow-wsl-root-client --output logs/runtime-preflight.json

The optional WSL root identity is limited to the local Docker client. The smoke
container runs as UID 65534 with no network, host mounts, or Linux capabilities.
Windows user data, environment variables, and unrelated image names are not logged.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess


BASE_IMAGE = "python@sha256:e697c81897302a4c4333bade000d98038fbb21eb064f8ee1fd42d02ebcd9d337"
TASKS = ("retro-console-soc", "embedding-drift-monitor", "session-window-debug")


def run(args, timeout=30):
    try:
        result = subprocess.run(args, capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    output = result.stdout + result.stderr
    encoding = "utf-16-le" if b"\x00" in output[:40] else "utf-8"
    return result.returncode, output.decode(encoding, errors="replace").strip()


def connection_state(exit_code, message):
    if exit_code == 0:
        return "reachable"
    if "permission denied" in message.lower() or "accessdenied" in message.lower():
        return "permission_denied"
    return "timeout" if exit_code == 124 else "unavailable"


def probe(distro, allow_root):
    result = {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "evidence": "observed_local_runtime",
        "windows_commands_on_path": {
            name: bool(shutil.which(name)) for name in ("wsl", "docker", "podman", "harbor")
        },
        "requested_distribution": distro,
        "benchmark_score_executions": 0,
    }
    if not result["windows_commands_on_path"]["wsl"]:
        result["runtime_status"] = "wsl_missing"
        return result

    base = ["wsl.exe", "-d", distro]
    default = base + ["--exec"]
    normal_rc, normal_msg = run(default + ["docker", "version", "--format", "{{.Server.Version}}"])
    result["default_user_docker"] = connection_state(normal_rc, normal_msg)
    client = default
    if normal_rc:
        if not allow_root:
            result["runtime_status"] = "default_client_unavailable"
            return result
        client = base + ["-u", "root", "--exec"]
    result["docker_client_identity"] = "distribution_default" if not normal_rc else "wsl_root"

    info_rc, info = run(client + ["docker", "info", "--format",
                                  "{{.ServerVersion}}|{{.OSType}}|{{.Architecture}}|{{.NCPU}}|{{.MemTotal}}|{{.CgroupVersion}}"])
    if info_rc:
        result["runtime_status"] = connection_state(info_rc, info)
        return result
    version, os_type, arch, cpus, memory, cgroup = info.split("|")
    result["engine"] = {"version": version, "os": os_type, "arch": arch, "cpus": int(cpus),
                        "memory_bytes": int(memory), "cgroup_version": cgroup}

    rc, images = run(client + ["docker", "image", "ls", "--no-trunc", "--format", "{{.ID}} {{.Repository}}"])
    if rc == 0:
        rows = [row.split(" ", 1) for row in images.splitlines() if " " in row]
        result["image_inventory"] = {
            "unique_ids": len({image_id for image_id, _ in rows}),
            "task_name_matches": {
                task: len({image_id for image_id, repo in rows if task in repo}) for task in TASKS
            },
            "interpretation": "Name matches do not establish availability by manifest digest.",
        }
    rc, _ = run(client + ["docker", "image", "inspect", BASE_IMAGE, "--format", "{{.Id}}"])
    if rc:
        result["runtime_status"] = "engine_reachable_smoke_image_uncached"
        return result
    smoke_code = (
        "import json,os,platform;"
        "print(json.dumps(dict(uid=os.geteuid(),python=platform.python_version(),"
        "network_interfaces=os.listdir('/sys/class/net'),"
        "root_read_only=bool(os.statvfs('/').f_flag & os.ST_RDONLY))))"
    )
    smoke_rc, smoke_output = run(client + [
        "docker", "run", "--rm", "--pull", "never", "--read-only", "--user", "65534:65534",
        "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--pids-limit", "32", "--cpus", "0.5", "--memory", "128m", BASE_IMAGE,
        "python", "-I", "-c", smoke_code,
    ])
    result["smoke"] = {"image": BASE_IMAGE, "exit_code": smoke_rc, "host_mounts": 0}
    if not smoke_rc:
        observed = json.loads(smoke_output)
        result["smoke"]["observed"] = observed
        if observed["uid"] == 65534 and observed["root_read_only"] and observed["network_interfaces"] == ["lo"]:
            result["runtime_status"] = "offline_nonroot_smoke_passed"
            return result
    result["runtime_status"] = "smoke_not_validated"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--distro", default="Ubuntu")
    parser.add_argument("--allow-wsl-root-client", action="store_true")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    report = probe(options.distro, options.allow_wsl_root_client)
    serialized = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if options.output:
        options.output.parent.mkdir(parents=True, exist_ok=True)
        options.output.write_text(serialized, encoding="utf-8")
    print(serialized, end="")
