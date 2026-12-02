"""Blind-grade new efficiency arms using exactly the intervention adjudication material."""

import argparse
from pathlib import Path
import sys

import efficiency_trial as efficiency
import grade_trial as grading
import run_trial as trial
from run_trial import runner, score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("export")
    efficiency.options(pack)
    pack.add_argument("--runtime", type=Path, default=trial.TRIAL)
    pack.add_argument("--timeout", type=int, default=180)
    pack.add_argument("--appendix", type=Path, required=True)
    run = commands.add_parser("grade")
    trial.call_options(run)
    run.add_argument("--groups", nargs="+", choices=efficiency.GROUPS, default=efficiency.GROUPS)
    run.add_argument("--only", nargs="+", metavar="CASE_ID")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--retry-invalid", action="store_true")
    args = parser.parse_args()
    args.blind_subdir, args.grade_subdir = "efficiency-blind", "efficiency-grades"
    if getattr(args, "repeat", 1) != 1 or args.timeout < 1:
        parser.error("Efficiency adjudication uses primary-round inputs and a positive timeout")
    args.repeat = 1
    if args.command == "grade":
        return grading.grade(args)
    tier = efficiency.selected_tier(args)
    original_index = score.read_json(args.runtime / "blind" / "rep-1" / "index.json")
    if (original_index["grading_mode"] != "common_fact_check_appendix" or
            original_index["appendix_sha256"] != runner.digest(args.appendix.read_bytes())):
        raise ValueError("The efficiency and intervention grading appendices differ")
    material = efficiency.collect_for_export(args, tier)
    return grading.export(args, materials=material, phase=f"evidence_efficiency_{tier}")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
