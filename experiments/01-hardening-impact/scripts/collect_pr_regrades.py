"""Inventory public regrade receipts on the experiment's focused pull requests.

Follow the public timeline's GET pagination as well as the initially visible
conversation. Only counts, job/commit IDs and source URLs are exported.
"""

import argparse
import csv
import io
import json
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/harbor-framework/terminal-bench"
FOCUS = {"adversarial", "natural", "mixed"}
JOB_URL = re.compile(r"https://hub\.harborframework\.com/jobs/([a-fA-F0-9-]{36})/?$")
COMMIT_URL = re.compile(r"https://github\.com/[^/]+/[^/]+/commit/([a-f0-9]{40})$")
TITLE = "regrade results"
COUNT_FIELDS = ["rescored", "changed", "up", "down", "rescore_failed", "skipped"]
RELEASE = "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, columns):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def release_registry(git_dir):
    """Read the source job IDs in the upstream release's submission manifests."""
    git = ["git", "-C", str(git_dir)]
    directory = f"{RELEASE}:leaderboard/submissions"
    names = subprocess.check_output(git + ["ls-tree", "--name-only", directory]).decode().splitlines()
    names = [name for name in names if name.endswith(".json")]
    refs = "\n".join(f"{directory}/{name}" for name in names) + "\n"
    data = io.BytesIO(subprocess.check_output(git + ["cat-file", "--batch"], input=refs.encode()))
    registry = {}
    for name in names:
        _, kind, size = data.readline().split()
        if kind != b"blob":
            raise ValueError(f"Missing submission manifest {name}")
        blob = json.loads(data.read(int(size)))
        data.readline()
        for url in blob["source_jobs"]:
            job = JOB_URL.fullmatch(url)
            job_id = job[1] if job else url
            if not re.fullmatch(r"[a-fA-F0-9-]{36}", job_id):
                raise ValueError(f"Unexpected source job URL in {name}")
            registry.setdefault(job_id, set()).add(name)
    return registry


def task_counts(line):
    match = re.match(r"^tasks/([\w.-]+)\s*:\s*(.*)", line)
    if not match:
        return None
    task, summary = match.groups()
    no_flips = re.match(r"no reward changes across (\d+) regraded trials?", summary)
    flips = re.match(r"(\d+) of (\d+) rewards? changed", summary)
    if not (flips or no_flips):
        # Other states include no matches, all skipped, or failed job launch.
        # Without a paired denominator they must not become 0-flip studies.
        return {"task_id": task, "parse_status": "no_paired_denominator",
                **dict.fromkeys(COUNT_FIELDS, None)}

    changed = int(flips[1]) if flips else 0
    n = int(flips[2]) if flips else int(no_flips[1])
    def count(pattern):
        observed = re.search(pattern, summary)
        return int(observed[1]) if observed else 0

    up = count(r"▲\s*(\d+)")
    down = count(r"▼\s*(\d+)")
    if up + down != changed or changed > n:
        raise ValueError(f"Inconsistent direction counts for {task}")
    return {
        "task_id": task, "parse_status": "paired_receipt",
        "rescored": n, "changed": changed, "up": up, "down": down,
        "rescore_failed": count(r"(\d+) could not be re-scored"),
        "skipped": count(r"(\d+) skipped"),
    }


def parse_jobs(comment):
    jobs = {}
    for box in comment.select("details"):
        heading = box.find("summary")
        if not heading or not heading.get_text(" ", strip=True).startswith("Harbor jobs"):
            continue
        for li in box.select("li"):
            links = li.select("a[href]")
            if not links or not links[0].get_text(" ", strip=True).startswith("Regrade job"):
                continue
            ids = [JOB_URL.fullmatch(link["href"]) for link in links]
            if len(ids) != 2 or not all(ids):
                raise ValueError("Unexpected Harbor source/regrade job pair")
            jobs[ids[0][1]] = (ids[1][1], links[1].get_text(" ", strip=True))
    return jobs


def parse_comment(pr, comment, timeline):
    host = comment.find_parent(id=re.compile(r"^issuecomment-\d+$"))
    if host is None:
        return None
    authors = {a.get_text(strip=True).lower() for a in host.select(".author")}
    if not authors.intersection({"github-actions", "github-actions[bot]"}):
        return None
    paragraphs = comment.find_all("p", recursive=False)
    if not paragraphs or paragraphs[0].get_text(" ", strip=True).lower() != TITLE:
        return None
    urls = [link["href"] for link in comment.select("sub a[href]")]
    tested = [match[1] for url in urls if (match := COMMIT_URL.fullmatch(url))]
    actions = [url for url in urls if "/actions/runs/" in url]
    timestamp = host.find("relative-time")
    ident = host["id"].split("-")[1]
    data = {
        "pr": pr, "comment_id": ident, "source_url": f"{REPO}/pull/{pr}#issuecomment-{ident}",
        "tested_sha": tested[-1] if tested else "", "actions_url": actions[-1] if actions else "",
        "created_at": timestamp.get("datetime", "") if timestamp else "",
        "timeline_source": timeline,
    }
    counts = []
    for paragraph in paragraphs[1:]:
        if not paragraph.get_text(" ", strip=True).startswith("tasks/"):
            continue
        item = task_counts(paragraph.get_text(" ", strip=True))
        if item:
            counts.append(item)
    return data, counts, parse_jobs(comment)


def fetch_conversation(pr):
    url = f"{REPO}/pull/{pr}"
    stack = [url]
    visited, receipts = set(), {}
    try:
        with requests.Session() as session:
            session.headers.update({"User-Agent": "bench-verifier-research-readonly/1"})
            while stack:
                current = stack.pop()
                if current in visited:
                    continue
                if len(visited) >= 50:
                    raise ValueError("pagination_limit")
                visited.add(current)
                headers = {"X-Requested-With": "XMLHttpRequest"} if current != url else {}
                response = session.get(current, headers=headers, timeout=(10, 45))
                response.raise_for_status()
                # Timeline fragments have no <meta charset>. Direction arrows
                # otherwise can be decoded as Windows-1252 by BeautifulSoup.
                page = BeautifulSoup(response.content.decode("utf-8"), "html.parser")
                if current == url and page.select_one(".comment-body") is None:
                    raise ValueError("unrecognized_conversation")
                for comment in page.select(".comment-body"):
                    record = parse_comment(pr, comment, "visible" if current == url else "expanded")
                    if record:
                        receipts[record[0]["comment_id"]] = record
                for form in page.select('form[action*="/timeline_more_items"]'):
                    nxt = urljoin(url, form["action"])
                    if urlparse(nxt)[:2] != ("https", "github.com"):
                        raise ValueError("unexpected_timeline_host")
                    if nxt not in visited:
                        stack.append(nxt)
        return pr, len(visited), receipts, "scanned"
    except requests.HTTPError as err:
        return pr, len(visited), receipts, f"http_{err.response.status_code}"
    except (requests.RequestException, ValueError) as err:
        return pr, len(visited), receipts, type(err).__name__ + ":" + str(err).split("?")[0]


def totals(rows):
    if not rows:
        return {"task_receipts": 0, "observed_prs": 0, "zero_change_receipts": None,
                **dict.fromkeys(COUNT_FIELDS, None)}
    return {"task_receipts": len(rows), "observed_prs": len({r["pr"] for r in rows}),
            "zero_change_receipts": sum(int(r["changed"]) == 0 for r in rows),
            **{column: sum(int(r[column]) for r in rows) for column in COUNT_FIELDS}}


def grouped(rows):
    return {"overall": totals(rows),
            **{group: totals([r for r in rows if r["source_type"] == group]) for group in sorted(FOCUS)}}


def summarize(index, task_rows, jobs):
    paired = [row for row in task_rows if row["parse_status"] == "paired_receipt"]
    if not all(row["created_at"].endswith("Z") for row in paired):
        raise ValueError("Cannot order a paired receipt without a UTC creation time")
    # The published date is the creation date, even if the bot later edited its comment.
    ordered = sorted(paired, key=lambda r: (r["created_at"], int(r["comment_id"])))
    latest = {(row["pr"], row["task_id"]): row for row in ordered}
    scope = Counter(row["source_scope"] for row in paired)
    regrade_ids = {row["regrade_job_id"] for row in jobs}
    return {
        "source_evidence": "recomputed_from_published_upstream_ci_receipts",
        "retrieved_on_utc": datetime.now(timezone.utc).date().isoformat(),
        "citation": f"{REPO}/blob/{RELEASE}/scripts/ci/hosted_regrade.py#L569-L674",
        "frame": dict(sorted(Counter(r["source_type"] for r in index).items())),
        "scan_status_prs": dict(sorted(Counter(r["scan_status"] for r in index).items())),
        "all_paired_receipts": grouped(paired),
        "latest_paired_receipt_per_pr_and_task": grouped(list(latest.values())),
        "latest_rule": "Latest creation timestamp (UTC) of the visible upstream bot comment with a parsed numeric denominator, ties by largest numeric issue-comment ID. Sticky edits may post-date creation. Selecting the latest can select a different tested SHA and source subset.",
        "workload": {
            "distinct_linked_github_action_runs": len({r["actions_url"] for r in task_rows if r["actions_url"]}),
            "distinct_linked_harbor_regrade_jobs": len(regrade_ids),
            "distinct_source_jobs": len({r["source_job_id"] for r in jobs}),
            "distinct_pr_sha_task_combinations": len({(r["pr"], r["tested_sha"], r["task_id"]) for r in paired}),
            "scope_classification_of_paired_receipts": dict(sorted(scope.items())),
        },
        "out_of_scope_examples_acknowledged_by_upstream_authors": [
            {"pr": 2535, "upstream": f"{REPO}/pull/2535",
             "fork_receipt": "https://github.com/walkerhughes/terminal-bench/pull/169#issuecomment-6603063448"},
            {"pr": 2297, "upstream": f"{REPO}/pull/2297",
             "fork_receipt": "https://github.com/walkerhughes/terminal-bench/pull/119#issuecomment-6337529376"},
        ],
        "scope_limitations": [
            "Counts are PR-version-by-trial comparisons. Original artifacts may recur across runs and patches.",
            "Source job IDs are checked against the frozen upstream leaderboard registry and the separate 4.1 chart's original job IDs. Registry membership establishes leaderboard provenance, not independent manual verification of every prompt or solution.",
            "Only currently visible upstream bot reports are counted. Missing or overwritten comments, fork runs, local runs, incomplete source jobs and human-only reports affect coverage. A missing receipt is not a zero-result run.",
            "Number changed is based on reward, including any numerical change supported by the bot. It is not an FP, FN, causal patch effect or independent correctness verdict. The compared baseline is a historical reward, not necessarily the integration parent.",
            "Rescore failures and skips are outside the numeric denominator. No reported change does not establish behavior on outputs without paired scores.",
            "Regrade jobs and workflow runs measure published maintenance work; no attribution of human hours, monetary cost, or avoided expenditure is made.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frame", type=Path, required=True, help="4.0 frame JSON from fetch_frame.py")
    parser.add_argument("--upstream-git", type=Path, required=True, help="Upstream checkout or bare repository")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    focal = {int(row["pr"]): row for row in read_csv(ROOT / "candidate_manifest.csv")
             if row["source_type"] in FOCUS}
    baseline_jobs = {row["job_id"] for row in json.loads(args.frame.read_bytes())}
    registry = release_registry(args.upstream_git)
    if len(focal) != 37:
        raise ValueError("Unexpected focused sampling frame")
    index, task_rows, job_rows = [], [], []
    with ThreadPoolExecutor(max_workers=args.workers) as workers:
        for pr, pages, receipts, status in workers.map(fetch_conversation, sorted(focal)):
            if len(receipts) == 0 and status == "scanned":
                status = "no_upstream_bot_receipt_observed"
            index.append({"pr": pr, "source_type": focal[pr]["source_type"],
                          "source_url": f"{REPO}/pull/{pr}", "scan_status": status,
                          "timeline_pages_read": pages, "public_bot_receipts": len(receipts)})
            for info, task_counts_list, jobs in sorted(receipts.values(), key=lambda x: x[0]["comment_id"]):
                in_chart = sum(source in baseline_jobs for source, _ in jobs.values())
                registered = sum(source in registry for source, _ in jobs.values())
                marked = sum(label.lower().endswith(("-cheat", ":cheat")) for _, label in jobs.values())
                if marked:
                    scope = "contains_cheat_named_job"
                elif jobs and registered == len(jobs):
                    scope = "all_sources_in_upstream_leaderboard_registry"
                elif jobs:
                    scope = "unmatched_job_ids_prompt_mix_unconfirmed"
                else:
                    scope = "source_jobs_unverified"
                for task in task_counts_list:
                    task_rows.append({**info, **task, "source_type": focal[pr]["source_type"],
                                      "source_scope": scope, "registry_job_ids": registered,
                                      "release_chart_job_ids": in_chart,
                                      "cheat_named_jobs": marked, "job_pairs": len(jobs)})
                for job_id, (source_id, label) in sorted(jobs.items()):
                    job_rows.append({"pr": pr, "comment_id": info["comment_id"], "source_url": info["source_url"],
                                     "regrade_job_id": job_id, "source_job_id": source_id,
                                     "source_job_name": label, "in_official_4_0_frame": source_id in baseline_jobs,
                                     "upstream_submission_files": ";".join(sorted(registry.get(source_id, ())))})
    write_csv(args.output/"pr_regrade_index.csv", index, list(index[0]))
    if task_rows:
        write_csv(args.output/"pr_regrade_tasks.csv", task_rows, list(task_rows[0]))
    if job_rows:
        write_csv(args.output/"pr_regrade_jobs.csv", job_rows, list(job_rows[0]))
    summary = summarize(index, task_rows, job_rows)
    (args.output / "pr_regrade_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Conversation scans:", Counter(row["scan_status"] for row in index))
    print("Task receipts:", len(task_rows), "documented regrade jobs:", len({r["regrade_job_id"] for r in job_rows}))


if __name__ == "__main__":
    main()
