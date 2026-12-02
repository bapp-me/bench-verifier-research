"""Export the TB 4.0 trial frame from the pinned official 4.1 chart, excluding later scores."""

import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.request import urlopen


CHART_URL = (
    "https://www.tbench.ai/_next/static/chunks/1xpds2txly3e1.js"
    "?dpl=dpl_GG7VcMAEo8nGnddg14wKoXiY3qJn"
)
CHART_SHA256 = "14f903535ef52d43097317c8b0979bf7babb80e9d0c2f4b4326b3152af3924f7"
JSON_SHA256 = "7bd4b87db378a324aa5b216858b5841b2bd296eba7672d55bee36c362afb0539"


def frame_from_chart(chart):
    if hashlib.sha256(chart).hexdigest() != CHART_SHA256:
        raise ValueError("Chart bytes differ from the frozen 2026-11-03 release chart.")
    match = re.search(r"JSON\.parse\(('(?:[^'\\]|\\.)*')\)", chart.decode("utf-8"))
    if not match:
        raise ValueError("Missing release chart data literal.")
    # Decode the data literal without evaluating any JavaScript.
    literal = ast.literal_eval(match.group(1))
    if hashlib.sha256(literal.encode("utf-8")).hexdigest() != JSON_SHA256:
        raise ValueError("Release chart data hash mismatch.")
    data = json.loads(literal)
    rows = []
    for task in data["tasks"]:
        trials = task["trials"]
        if len(trials) != 175 or Counter(t["submission"] for t in trials) != {i: 5 for i in range(35)}:
            raise ValueError(f"Unexpected trial/configuration counts for {task['task']}.")
        for trial in trials:
            if type(trial["before"]) is not bool:
                raise ValueError(f"Missing binary 4.0 score for {trial['id']}.")
            config_index = trial["submission"]
            config = data["submissions"][config_index]
            rows.append({
                "task_id": task["task"],
                "trial_id": trial["id"],
                "job_id": trial["job"],
                "original_score": int(trial["before"]),
                "config_index": config_index,
                "model": config["model"],
                "harness": config["agent"],
                "effort": config["effort"],
            })
    if len(rows) != 11550 or len({r["trial_id"] for r in rows}) != len(rows):
        raise ValueError("Incomplete frame or duplicate trial ID.")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Destination frame JSON.")
    parser.add_argument("--chart", type=Path, help="Use an already downloaded pinned chart file.")
    args = parser.parse_args()
    if args.chart:
        chart = args.chart.read_bytes()
    else:
        with urlopen(CHART_URL, timeout=90) as response:
            chart = response.read()
    frame = frame_from_chart(chart)
    encoded = (json.dumps(frame, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(encoded)
    print(f"{len(frame)} original trial rows; sha256={hashlib.sha256(encoded).hexdigest()}")


if __name__ == "__main__":
    main()
