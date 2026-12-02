"""Acquire the frozen six additional ordinary session-window trials into a private cache."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path

from fetch_ordinary_artifacts import ROOT, SPEC, acquisition, request_json


def product_fingerprint(folder):
    inventory = json.loads((folder/"file-inventory.json").read_bytes())
    contents = sorted((x["path"],x["sha256"]) for x in inventory if x["path"].startswith("artifacts/app/app/"))
    return hashlib.sha256(json.dumps(contents,separators=(",",":")).encode()).hexdigest()


def fetch(cache):
    if cache.resolve().is_relative_to(ROOT.parents[1]):
        raise ValueError("Choose a cache outside the repository.")
    draw_path = ROOT/"sources/session_window_followup_draw.json"
    frozen = json.loads(draw_path.read_bytes())
    draw_hash = hashlib.sha256(draw_path.read_bytes()).hexdigest()
    task = frozen["task_id"]
    SPEC[task] = ["/app/app"]
    with (ROOT/"evidence/session_window_artifacts.csv").open(encoding="utf-8", newline="") as f:
        known=list(csv.DictReader(f))
    calibration_ids=set(frozen["excluded_hub_and_archive_ids"])
    calibration_products={product_fingerprint(cache/"calibration"/r["trial_id"]) for r in known}
    def get(row):
        base = {
            **row, "unit_id":frozen["unit_id"], "v0_commit_sha":known[0]["v0_commit_sha"],
            "panel":"ordinary_followup", "known_use":"unknown", "draw_file_sha256":draw_hash,
        }
        job=request_json("/jobs/"+row["job_id"])["job"]
        result=acquisition(base,cache,{row["job_id"]:job},descriptor_only_ids=set())
        result["product_content_sha256"]="NA"
        if result["capture_status"]=="all_declared_ok":
            folder=cache/"ordinary"/row["trial_id"]
            fingerprint=product_fingerprint(folder)
            result["product_content_sha256"]=fingerprint
            if result["archive_trial_id"] in calibration_ids or fingerprint in calibration_products:
                result["data_status"]="excluded_calibration_alias_or_duplicate_product"
            elif result["extra_instructions_observed"]!="no_in_visible_fields":
                result["data_status"]="unconfirmed_ordinary_configuration"
        return result
    rows=[r for st in frozen["strata"].values() for r in st["selected"]]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(get, rows))
    output=ROOT/"evidence/session_window_followup_artifacts.csv"
    with output.open("w", encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    for r in results:
        print(r["trial_id"],r["capture_status"],r["data_status"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,required=True)
    fetch(parser.parse_args().cache)
