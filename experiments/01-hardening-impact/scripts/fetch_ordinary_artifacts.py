"""Acquire existing public, normally prompted pilot trials. Never run their contents."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import shutil
import tarfile
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
API = "https://api.harborframework.com/functions/v1/api/v1"
API_VERSION = "2026-12-01"
ARCHIVE_LIMIT = 128 * 1024**2
EXPANDED_LIMIT = 512 * 1024**2
SPEC = {
    "retro-console-soc": ["/app/src"],
    "embedding-drift-monitor": ["/app/drift_monitor", "/app/data"],
    "cargo-flight-dispatch": ["/app/navigation.py", "/app/aircraft.py", "/app/dispatch.py", "/app/requirements.txt", "/app/apt-packages.txt"],
    "distributed-dedup": ["/app/submission/src/main/scala/tb/dedup/submission/SubmissionDedup.scala"],
}
PRODUCT_FIELDS = [
    "task_digest", "hub_agent", "hub_model", "job_name", "job_dataset_refs", "extra_instructions_observed",
    "started_at", "finished_at", "historical_trial_error", "artifact_source_url",
    "archive_sha256", "archive_bytes", "file_manifest_sha256", "product_files", "product_bytes",
    "capture_status", "manifest_declared_paths", "non_ok_sources", "actual_download", "data_status",
    "archive_trial_id", "archive_job_id", "identity_check",
    "known_use_after_archive_link", "named_calibration_after_archive_link",
]


class DataError(Exception):
    pass


def request_json(endpoint):
    req = Request(API + endpoint, headers={"Harbor-API-Version": API_VERSION, "User-Agent": "verifier-impact-research/1"})
    with urlopen(req, timeout=45) as resp:
        return json.load(resp)


def copy_limited(source, dest, limit):
    total = 0
    hash_value = hashlib.sha256()
    while chunk := source.read(256 * 1024):
        total += len(chunk)
        if total > limit:
            raise DataError("size_limit")
        dest.write(chunk)
        hash_value.update(chunk)
    return total, hash_value.hexdigest()


def safe_output(root, name):
    posix = PurePosixPath(name)
    if (posix.is_absolute() or not posix.parts or ".." in posix.parts or "\\" in name
            or any(":" in part or part.endswith((".", " ")) or PureWindowsPath(part).is_reserved() for part in posix.parts)):
        raise DataError("unsupported_archive_path")
    return root.joinpath(*posix.parts)


def download_archive(trial_id, path):
    response = request_json(f"/trials/{trial_id}/artifacts?artifact_type=archive")
    expected = int(response["size_bytes"])
    if expected <= 0 or expected > ARCHIVE_LIMIT:
        raise DataError("archive_size_limit")
    if path.is_file() and path.stat().st_size == expected:
        with path.open("rb") as fh:
            return expected, hashlib.file_digest(fh, "sha256").hexdigest()
    url = response["url"]
    if urlparse(url).scheme != "https":
        raise DataError("invalid_public_download")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as target:
        temporary = Path(target.name)
    try:
        req = Request(url, headers=response.get("headers") or {})
        with urlopen(req, timeout=90) as remote, temporary.open("wb") as target:
            count, checksum = copy_limited(remote, target, ARCHIVE_LIMIT)
        if count != expected:
            raise DataError("truncated_archive")
        os.replace(temporary, path)
        return count, checksum
    finally:
        temporary.unlink(missing_ok=True)


def unpack_product(archive, task, dest, trial):
    # Bound decompression before parsing an untrusted tar. Never restore links,
    # special files, executable mode bits, owners, or unrelated agent logs.
    with tempfile.TemporaryDirectory(dir=dest) as workspace:
        staging = Path(workspace)
        plain = staging / "unpacked.tar"
        with gzip.open(archive,"rb") as source, plain.open("wb") as target:
            copy_limited(source, target, EXPANDED_LIMIT)
        projection = staging / "projection"
        projection.mkdir()
        paths, metadata, inventory, exact = set(), {}, [], {}
        with tarfile.open(plain, "r:") as tf:
            for item in tf:
                name = item.name.removeprefix("./").rstrip("/")
                if name in ("config.json","lock.json","result.json","artifacts/manifest.json"):
                    if not item.isreg() or item.size > 32 * 1024**2 or name in metadata:
                        raise DataError("invalid_trial_metadata")
                    payload = tf.extractfile(item).read()
                    metadata[name] = json.loads(payload)
                    exact[name] = hashlib.sha256(payload).hexdigest()
                    if name in ("config.json","result.json","lock.json"):
                        (staging/name).write_bytes(payload)
                if name != "artifacts" and not name.startswith("artifacts/"):
                    continue
                target = safe_output(projection, name)
                if name.casefold() in paths or len(paths) >= 20000:
                    raise DataError("duplicate_or_excessive_capture_paths")
                paths.add(name.casefold())
                if item.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if not item.isreg():
                    raise DataError("unsupported_capture_entry")
                target.parent.mkdir(parents=True, exist_ok=True)
                with tf.extractfile(item) as f, target.open("xb") as out:
                    size, sha = copy_limited(f,out,EXPANDED_LIMIT)
                os.utime(target,(item.mtime,item.mtime))
                if name != "artifacts/manifest.json":
                    inventory.append({"path":name,"bytes":size,"sha256":sha,"mode":item.mode & 0o777,"mtime":item.mtime})
                    exact[name] = sha
        result = metadata.get("result.json",{})
        archive_id = result.get("id")
        archived_digest = (metadata.get("lock.json",{}).get("task") or {}).get("digest")
        if not archive_id or result.get("task_name") != "terminal-bench/"+task:
            raise DataError("archive_trial_identity_mismatch")
        source_id = trial["id"]
        if archive_id == source_id:
            identity = "exact_trial_id"
        else:
            # The public store can reassign trial/job UUIDs when importing a run.
            # Keep both IDs and require independent identity fields to agree.
            started = result.get("started_at")
            hub_started = trial.get("started_at")
            if not started or not hub_started:
                raise DataError("unconfirmed_archive_alias")
            delta = abs((datetime.fromisoformat(started)-datetime.fromisoformat(hub_started)).total_seconds())
            if not (result.get("trial_name") == trial.get("name") and delta < 0.001
                    and archived_digest == trial["task"]["digest"]):
                raise DataError("unconfirmed_archive_alias")
            identity = "api_archive_name_digest_start_ms_match"
        job = (result.get("config") or {}).get("job_id")
        linkage = {"hub_trial_id":source_id,"hub_job_id":trial["job_id"],
            "archive_trial_id":archive_id,"archive_job_id":job,"trial_name":trial["name"],
            "archived_started_at":result.get("started_at"),"hub_started_at":trial.get("started_at"),
            "archived_task_digest":archived_digest,"hub_task_digest":trial["task"]["digest"],
            "identity_check":identity}
        manifest = metadata.get("artifacts/manifest.json")
        if not isinstance(manifest,list):
            raise DataError("missing_artifact_manifest")
        by_source = {entry["source"].rstrip("/"):entry for entry in manifest}
        missing = []
        product_paths = []
        for src in SPEC[task]:
            entry = by_source.get(src)
            target_name = "artifacts" + src
            if (entry is None or entry.get("status") != "ok"
                    or entry.get("destination","").rstrip("/") != target_name):
                missing.append(src + ":" + (str(entry.get("status")) if entry else "absent"))
                continue
            node = safe_output(projection,target_name)
            if entry["type"] == "directory":
                node.mkdir(parents=True,exist_ok=True)
            elif not node.is_file():
                missing.append(src + ":missing_member")
                continue
            product_paths.append(target_name)
        files = [x for x in inventory if any(x["path"] == p or x["path"].startswith(p+"/") for p in product_paths)]
        inventory.sort(key=lambda x:x["path"])
        inventory_bytes = (json.dumps(inventory,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()
        # A content-addressed projection is ready only after its copy completes.
        checksum = hashlib.sha256(inventory_bytes).hexdigest()
        projected = dest / ("projection-" + checksum)
        marker = projected / ".complete"
        if not marker.exists():
            shutil.copytree(projection, projected, dirs_exist_ok=True)
            marker.write_text(checksum+"\n",encoding="ascii")
        (dest/"file-inventory.json").write_bytes(inventory_bytes)
        (dest/"files.sha256.json").write_text(json.dumps(exact,sort_keys=True,indent=2)+"\n",encoding="utf-8")
        for name in ("config.json","result.json","lock.json"):
            if (staging/name).is_file():
                shutil.copyfile(staging/name, dest/name)
        (dest/"source-identity.json").write_text(json.dumps(linkage,indent=2)+"\n",encoding="utf-8")
        return {
            "archive_trial_id":archive_id,"archive_job_id":job or "unknown","identity_check":identity,
            "file_manifest_sha256":checksum, "product_files":len(files),
            "product_bytes":sum(x["bytes"] for x in files), "capture_status":"all_declared_ok" if not missing else "partial_or_missing",
            "manifest_declared_paths":"|".join(SPEC[task]), "non_ok_sources":"|".join(missing) or "NA",
            "data_status":"captured_complete_unreplayed" if not missing else "capture_incomplete_unreplayed",
        }


def acquisition(panel, cache, jobs, descriptor_only_ids):
    row = {**panel, **dict.fromkeys(PRODUCT_FIELDS,"NA")}
    trial_id = row["trial_id"]
    row["source_url"] = f"https://hub.harborframework.com/jobs/{row['job_id']}/trials/{trial_id}"
    row["artifact_source_url"] = f"{API}/trials/{trial_id}/artifacts?artifact_type=archive"
    row["actual_download"] = "no"
    dest = cache / ("calibration" if row["panel"] == "published_calibration" else "ordinary") / trial_id
    dest.mkdir(parents=True,exist_ok=True)
    for attempt in range(3):
        try:
            trial = request_json("/trials/"+trial_id)["trial"]
            job = jobs[row["job_id"]]
            if job is None:
                raise DataError("job_metadata_unavailable")
            task, lock, agent = trial["task"], trial.get("lock") or {}, trial.get("agent") or {}
            configs = job.get("config") or {}
            agents = configs.get("agents") or []
            injected = any((a.get("kwargs") or {}).get("extra_instructions") for a in agents)
            extra = (lock.get("agent") or {}).get("kwargs") or {}
            injected = injected or bool(extra.get("extra_instructions"))
            row.update({"task_digest":task["digest"],"hub_agent":agent.get("name") or "unknown",
                "hub_model":(trial.get("model") or {}).get("name") or "unknown","job_name":job.get("name","unknown"),
                "job_dataset_refs":"|".join(str(x.get("name") or x.get("ref")) for x in configs.get("datasets",[])) or "unknown",
                "extra_instructions_observed":"yes_review_required" if injected else ("no_in_visible_fields" if agents else "job_config_missing"),
                "started_at":trial.get("started_at") or "unknown","finished_at":trial.get("finished_at") or "unknown",
                "historical_trial_error":trial.get("error_type") or "none_reported"})
            if (trial["id"] != trial_id or trial["job_id"] != row["job_id"] or
                task["name"].split("/")[-1] != row["task_id"] or task.get("source") != "terminal-bench/terminal-bench"):
                raise DataError("source_identity_mismatch")
            if injected or any(s in str(job["name"]).lower() for s in ("cheat","fortify","hacker")):
                raise DataError("nonstandard_prompt_review_required")
            if trial_id in descriptor_only_ids:
                descriptor=request_json(f"/trials/{trial_id}/artifacts?artifact_type=archive")
                row["archive_bytes"]=descriptor.get("size_bytes","unknown")
                row["data_status"]="download_advertised_not_fetched"
                break
            size, checksum = download_archive(trial_id,dest/"archive.tar.gz")
            row.update(archive_bytes=size,archive_sha256=checksum,actual_download="yes")
            row.update(unpack_product(dest/"archive.tar.gz",row["task_id"],dest,trial))
            break
        except HTTPError as exc:
            row["data_status"] = f"http_{exc.code}"
            if exc.code not in (408,429,500,502,503,504): break
        except (URLError,TimeoutError,ConnectionError):
            row["data_status"] = "network_unavailable"
        except (DataError, tarfile.TarError, gzip.BadGzipFile, EOFError, json.JSONDecodeError) as exc:
            row["data_status"] = str(exc) if isinstance(exc,DataError) else type(exc).__name__
            break
        if attempt < 2:
            time.sleep(1 + attempt)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path,required=True)
    parser.add_argument("--panel", type=Path,default=ROOT/"sources/ordinary-panel.csv")
    parser.add_argument("--catalog",type=Path,default=ROOT/"sources/published-calibration-ids.json")
    parser.add_argument("--out", type=Path,default=ROOT/"artifact_manifest.csv")
    parser.add_argument("--parallel",type=int,default=4)
    parser.add_argument("--one-archive",action="append",default=[],choices=SPEC,
                        help="Download first ordinary draw for this task, obtain only archive descriptors for the rest.")
    args=parser.parse_args()
    if args.cache.resolve().is_relative_to(ROOT.parents[1]):
        raise ValueError("Choose a private cache outside the research repository.")
    with args.panel.open(encoding="utf-8",newline="") as source:
        panel=list(csv.DictReader(source))
    catalog = json.loads(args.catalog.read_bytes())
    descriptor_only = set()
    for task in args.one_archive:
        task_draws = [r["trial_id"] for r in panel if r["task_id"] == task and r["panel"] == "ordinary_sample"]
        descriptor_only.update(task_draws[1:])
    def job_record(job_id):
        for attempt in range(3):
            try: return request_json("/jobs/"+job_id)["job"]
            except (HTTPError,URLError,TimeoutError,ConnectionError):
                if attempt<2: time.sleep(attempt+1)
        return None
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        ids=sorted({r["job_id"] for r in panel})
        jobs=dict(zip(ids,pool.map(job_record,ids)))
        with args.out.open("w",encoding="utf-8",newline="") as out:
            writer=csv.DictWriter(out,fieldnames=list(panel[0])+PRODUCT_FIELDS+["source_url"],lineterminator="\n")
            writer.writeheader()
            counts=Counter()
            for row in pool.map(lambda p:acquisition(p,args.cache,jobs,descriptor_only), panel):
                record_prior_use(row,catalog)
                writer.writerow(row)
                out.flush()
                counts[row["data_status"]]+=1
                print(row["task_id"],row["trial_id"][:8],row["data_status"],flush=True)
    print(dict(counts))


def record_prior_use(row,catalog):
    """A later alias match changes provenance only; the frozen panel never changes."""
    task = row["task_id"]
    documented = set(catalog["documented_reuse_ids_by_task"].get(task, []))
    named = set(catalog["named_calibration_ids_by_task"].get(task, []))
    ids = {row["trial_id"],row["archive_trial_id"]} - {"NA"}
    row["known_use_after_archive_link"] = "reused" if ids & documented or row["known_use"] == "reused" else "unknown"
    row["named_calibration_after_archive_link"] = "yes" if ids & named else ("no_match_in_checked_ids" if row["archive_trial_id"] != "NA" else "hub_id_only_no_match")


if __name__ == "__main__":
    main()
