"""Read public task configuration, verify Git object identities, and record the pilot resource contracts."""

import csv
import hashlib
import json
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]


def source(row):
    return ("https://raw.githubusercontent.com/harbor-framework/terminal-bench/"
            f"{row['commit_sha']}/tasks/{row['task_id']}/task.toml")


def fetch_profile(row):
    with urlopen(source(row), timeout=30) as response:
        body = response.read()
    header = f"blob {len(body)}\0".encode("ascii")
    if hashlib.sha1(header + body).hexdigest() != row["task_toml_git_blob"]:
        raise ValueError(f"Unexpected Git object at {source(row)}")
    config = tomllib.loads(body.decode("utf-8"))
    return {key: config.get(key) for key in ("environment", "verifier", "agent", "artifacts")}


def main():
    sample = json.loads((ROOT / "sampling.json").read_text(encoding="utf-8"))
    panel = set(sample["known_anchors"] + sample["initial_probes"])
    with (ROOT / "versions.csv").open(encoding="utf-8", newline="") as stream:
        versions = [r for r in csv.DictReader(stream) if r["unit_id"] in panel]
    unique = {r["task_toml_git_blob"]: r for r in versions}
    with ThreadPoolExecutor(max_workers=4) as pool:
        profiles = dict(zip(unique, pool.map(fetch_profile, unique.values()), strict=True))
    baseline = {r["unit_id"]: profiles[r["task_toml_git_blob"]] for r in versions if r["version"] == "V0"}
    rows = []
    for r in versions:
        p = profiles[r["task_toml_git_blob"]]
        rows.append({
            "unit_id": r["unit_id"], "version": r["version"], "commit_sha": r["commit_sha"],
            "source_url": source(r), "git_blob": r["task_toml_git_blob"], "configuration": p,
            "changed_contract_sections_vs_v0": [key for key in p if p[key] != baseline[r["unit_id"]][key]],
        })
    result = {
        "scope": "Upstream declared environment, verifier, agent and artifact configuration; actual image availability, wall time, spending, and restoration fidelity require separate measurements. Null denotes an absent field.",
        "rows": rows,
    }
    with (ROOT / "sources" / "panel_resources.json").open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(f"Verified {len(unique)} Git blobs for {len(rows)} version roles across {len(panel)} pilot units")


if __name__ == "__main__":
    main()
