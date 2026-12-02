"""Rebuild the pilot's Git/version metadata and outcome-independent candidate order."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from functools import lru_cache
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://github.com/harbor-framework/terminal-bench"
OLD = "452bf305c6daa62fc59061d22133a7cbc7c1572e"
RELEASE = "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440"
SEED = 20261202
ANCHORS = (2302, 2134, 2455, 2461, 1990, 2060)
CORRECTIONS = {2302: 2472, 2134: 2473}
INPUT = ROOT / "sources" / "pr_coding.csv"


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def export(git_dir, out):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(git_dir), *args]).decode("utf-8")

    for tag, sha in (("v4.0.0", OLD), ("v4.1.0", RELEASE)):
        if git("rev-parse", f"{tag}^{{commit}}").strip() != sha:
            raise ValueError(f"Tag mismatch: {tag}")

    with INPUT.open(encoding="utf-8", newline="") as stream:
        coding = {row["integration_sha"]: row for row in csv.DictReader(stream)}
    log = git("log", "--first-parent", "--diff-merges=first-parent", "--no-renames",
              "--name-only", "--format=BLOCK|%H|%P|%cI", f"{OLD}..{RELEASE}")
    history = {}
    all_commits = 0
    for block in log.split("BLOCK|")[1:]:
        header, *paths = block.strip().splitlines()
        sha, parents, timestamp = header.split("|")
        all_commits += 1
        tasks = sorted({m.group(1) for path in paths
                        if (m := re.match(r"^tasks/([^/]+)/tests/", path))})
        if tasks:
            history[sha] = (parents.split()[0], timestamp, tasks)
    if set(history) != set(coding) or len(history) != 80 or all_commits != 170:
        raise ValueError("Git first-parent history differs from the frozen frame")

    @lru_cache(maxsize=None)
    def snapshot(commit, task):
        # ls-tree reads tree objects only; no candidate or test code is obtained/executed.
        lines = git("ls-tree", "-r", "-t", commit, "--", f"tasks/{task}/").splitlines()
        objects = {}
        for line in lines:
            metadata, path = line.split("\t", 1)
            rel = path.removeprefix(f"tasks/{task}/")
            objects[rel] = metadata.split()[2]
        for required in ("tests", "instruction.md", "task.toml", "environment"):
            if required not in objects:
                raise ValueError(f"Missing {required} in {commit} for {task}")
        return objects

    sha_by_pr = {int(v["pr"]): sha for sha, v in coding.items()}
    anchor_tasks = {history[sha_by_pr[p]][2][0] for p in ANCHORS}
    candidates, versions = [], []
    for sha, data in sorted(coding.items(), key=lambda item: int(item[1]["pr"])):
        pr = int(data["pr"])
        parent, timestamp, tasks = history[sha]
        unit = f"pr{pr}-{data['unit_suffix']}"
        role = "scope_review"
        if pr in ANCHORS:
            role = "known_anchor"
        elif pr in CORRECTIONS.values():
            role = "anchor_followup"
        elif data["scope"] == "screen_only":
            role = "other_discovery_source"
        elif data["source_type"] != "adversarial":
            role = "source_or_direction_control_review"
        elif anchor_tasks.intersection(tasks):
            role = "overlaps_known_anchor_task"
        elif data["scope"] == "single" and data["direction"] == "tighten":
            role = "provisional_draw_frame"

        pr_url = f"{UPSTREAM}/pull/{pr}"
        candidates.append({
            "unit_id": unit, "pr": pr, "task_id": ";".join(tasks),
            "source_type": data["source_type"], "source_evidence_urls": data["source_evidence_urls"],
            "rule_description": data["rule_description"], "scope": data["scope"],
            "direction": data["direction"], "stratum": data["stratum"],
            "audit_cluster": data["audit_cluster"], "selection_role": role,
            "artifact_eligibility": "not_evaluated_by_freeze",
            "integration_time": timestamp, "parent_sha": parent, "commit_sha": sha,
            "source_url": pr_url, "data_status": "git_verified_source_coded",
        })
        if data["scope"] == "screen_only":
            continue
        if len(tasks) != 1:
            raise ValueError(f"Task-level unit requires review: {pr}")
        task = tasks[0]
        v2 = sha_by_pr[CORRECTIONS[pr]] if pr in CORRECTIONS else RELEASE
        baseline = snapshot(parent, task)
        initial = snapshot(sha, task)
        final = snapshot(v2, task)
        release = snapshot(RELEASE, task)
        v1_variation = sorted(p for p in set(baseline) | set(initial)
                              if p.startswith("tests/") and baseline.get(p) != initial.get(p))
        for label, ver, files in (("V0", parent, baseline), ("V1", sha, initial),
                                  ("V2", v2, final), ("release", RELEASE, release)):
            versions.append({
                "unit_id": unit, "task_id": task, "pr": pr, "version": label,
                "commit_sha": ver, "version_role": {
                    "V0": "immediate_first_parent", "V1": "integration_commit",
                    "V2": "followup_commit" if pr in CORRECTIONS else "release_tag",
                    "release": "release_tag",
                }[label],
                "source_url": f"{UPSTREAM}/tree/{ver}/tasks/{task}",
                "instruction_git_blob": files["instruction.md"],
                "instruction_url": f"{UPSTREAM}/blob/{ver}/tasks/{task}/instruction.md",
                "environment_git_tree": files["environment"], "verifier_git_tree": files["tests"],
                "task_toml_git_blob": files["task.toml"],
                "instruction_matches_v0": int(files["instruction.md"] == baseline["instruction.md"]),
                "environment_tree_matches_v0": int(files["environment"] == baseline["environment"]),
                "verifier_tree_matches_v1": int(files["tests"] == initial["tests"]),
                "task_toml_matches_v0": int(files["task.toml"] == baseline["task.toml"]),
                "v0_v1_verifier_paths_changed": len(v1_variation), "v0_v1_diff_url": f"{UPSTREAM}/compare/{parent}...{sha}",
                "data_status": "git_objects_verified_runtime_not_calibrated",
            })

    target = [r for r in candidates if r["selection_role"] == "provisional_draw_frame"]
    def rank(row):
        key = f"{SEED}|{row['stratum']}|{row['unit_id']}".encode("ascii")
        return hashlib.sha256(key).digest()
    pools = {k: sorted((r for r in target if r["stratum"] == k), key=rank)
             for k in ("semantic", "execution")}
    first = pools["semantic"][0]
    # The second probe covers a different task and audit batch when available.
    different = [r for r in pools["execution"] if r["audit_cluster"] != first["audit_cluster"]]
    second = (different or pools["execution"])[0]
    probe = [first["unit_id"], second["unit_id"]]
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "candidate_manifest.csv", candidates)
    write_csv(out / "versions.csv", versions)
    sampling = {
        "method_status": "provisional metadata draw, before this experiment's artifact-level scores",
        "upstream": UPSTREAM, "v4_0_0": OLD, "v4_1_0": RELEASE, "seed": SEED,
        "population": {"first_parent_commits": all_commits, "verifier_touching_commits": len(history),
                       "focused_source_commits": len(versions) // 4,
                       "source_counts": dict(sorted(Counter(r["source_type"] for r in candidates).items()))},
        "coding_sha256": hashlib.sha256(INPUT.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "rule": "Non-anchor tasks from adversarial-source tighten integrations with a single identified rule. Unresolved bundles, mixed origins and corrective follow-ups are tracked separately.",
        "ordering": "Sort each stratum by ascending binary SHA256 of 20261202|stratum|unit_id (ASCII). Take first semantic, then first execution from another audit cluster if possible. Remaining order within each stratum is fixed.",
        "known_anchors": [next(r["unit_id"] for r in candidates if r["pr"] == pr) for pr in ANCHORS],
        "ranked_frame": {k: [r["unit_id"] for r in rows] for k, rows in pools.items()},
        "initial_probes": probe,
        "reserve_order": {k: [r["unit_id"] for r in rows if r["unit_id"] not in probe]
                          for k, rows in pools.items()},
        "unit_sampling_weight": None,
        "inference": "Purposeful anchor exclusions and audit-cluster preference. Replay eligibility, restoration, and held-out status are separate gates. No benchmark-wide weighting or prevalence claim.",
    }
    (out / "sampling.json").write_text(json.dumps(sampling, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(candidates)} integrations; {len(versions)} version rows; probes {', '.join(probe)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, required=True,
                        help="Local upstream Terminal-Bench Git repository containing the two release tags")
    parser.add_argument("--out", type=Path, default=ROOT, help="Output directory (default: experiment directory)")
    args = parser.parse_args()
    export(args.git_dir, args.out)
