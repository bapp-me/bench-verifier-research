"""Record read-only toolchain and layer identity for the two Docker replay tasks."""

import argparse
import json
from pathlib import Path
import subprocess

from replay_paired import CONFIG, RETRO_RELEASE_IMAGE, VERSIONS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = []
    for task, versions in VERSIONS.items():
        images = [(v, CONFIG[task][0] + ":" + sha[:12] + "-lf") for v,sha in versions.items()]
        if task == "retro-console-soc":
            images.append(("v2-published", RETRO_RELEASE_IMAGE))
        for version, tag in images:
            record = json.loads(subprocess.check_output(["docker","image","inspect",tag]))[0]
            cmd = ["docker","run","--rm","--network","none","--user","65534:65534","--read-only",
                   "--security-opt","no-new-privileges","--cap-drop","ALL","--memory","256m","--cpus","1",
                   record["Id"]]
            packages = ["pytest","pytest-json-ctrf","harbor-rewardkit"]
            if task == "embedding-drift-monitor":
                packages += ["numpy","scipy"]
            query = ("import importlib.metadata as m,sys,json;"
                     "v={d.metadata['Name'].lower():d.version for d in m.distributions() if d.metadata['Name']};"
                     "print(json.dumps({'python':sys.version.split()[0],'packages':{p:v.get(p) for p in sys.argv[1:]}}))")
            software = json.loads(subprocess.check_output(cmd + ["python3","-I","-c",query,*packages]))
            if task == "retro-console-soc":
                software["rpm"] = subprocess.check_output(cmd+["rpm","-q","verilator","yosys","nextpnr","gcc-c++"],
                                                          text=True).splitlines()
            result.append({"task_id":task,"version":version,"tag":tag,"image_id":record["Id"],
                           "size_bytes":record["Size"],"layers":record["RootFS"]["Layers"],"software":software})
    args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
