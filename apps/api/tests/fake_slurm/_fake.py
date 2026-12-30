"""Fake SLURM commands for the tests: sbatch, squeue, sacct and scancel.

State lives in $FAKE_SLURM_DIR/state.json ({job id: {"state", "exit"}}), and
every call is appended to $FAKE_SLURM_DIR/calls.log. FAKE_SLURM_MODE chooses
what sbatch does:

* run (default): run the batch script now with bash, honouring its
  #SBATCH --chdir/--output/--error lines; the job ends COMPLETED or FAILED
  by its exit code.
* pending: queue it without running (squeue shows PENDING).
* fail: refuse the submission (exit 1).
* down: every command fails as if the controller were unreachable.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

DIR = Path(os.environ["FAKE_SLURM_DIR"])
STATE = DIR / "state.json"
ACTIVE = {"PENDING", "RUNNING", "CONFIGURING", "COMPLETING"}


def load() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save(state: dict) -> None:
    STATE.write_text(json.dumps(state))


def log(cmd: str, args: list[str]) -> None:
    with (DIR / "calls.log").open("a") as f:
        f.write(" ".join([cmd, *args]) + "\n")


def sbatch(args: list[str]) -> int:
    mode = os.environ.get("FAKE_SLURM_MODE", "run")
    if mode == "fail":
        print("sbatch: error: Batch job submission failed: Invalid account", file=sys.stderr)
        return 1
    script = Path(args[-1])
    directives = {}
    for line in script.read_text().splitlines():
        if line.startswith("#SBATCH --") and "=" in line:
            key, value = line[len("#SBATCH --") :].split("=", 1)
            directives[key] = value
    state = load()
    job_id = str(1000 + len(state) + 1)
    if mode == "pending":
        state[job_id] = {"state": "PENDING", "exit": "0:0"}
    else:
        with (
            open(directives["output"], "w") as out,
            open(directives.get("error", directives["output"]), "w") as err,
        ):
            rc = subprocess.run(
                ["bash", str(script)], cwd=directives["chdir"], stdout=out, stderr=err
            ).returncode
        state[job_id] = {"state": "COMPLETED" if rc == 0 else "FAILED", "exit": f"{rc}:0"}
    save(state)
    print(job_id)  # --parsable: the id alone
    return 0


def squeue(args: list[str]) -> int:
    ids = args[args.index("--jobs") + 1].split(",") if "--jobs" in args else []
    for job_id, info in load().items():
        if job_id in ids and info["state"] in ACTIVE:
            print(f"{job_id}|{info['state']}")
    return 0


def sacct(args: list[str]) -> int:
    ids = args[args.index("--jobs") + 1].split(",") if "--jobs" in args else []
    for job_id, info in load().items():
        if job_id in ids:
            print(f"{job_id}|{info['state']}|{info['exit']}")
    return 0


def scancel(args: list[str]) -> int:
    state = load()
    for job_id in args:
        if job_id in state:
            state[job_id]["state"] = "CANCELLED by 1000"
    save(state)
    return 0


def main() -> int:
    # Called as: python _fake.py <command> <args...> (see tests/test_slurm.py).
    cmd, args = sys.argv[1], sys.argv[2:]
    log(cmd, args)
    if os.environ.get("FAKE_SLURM_MODE") == "down":
        print(f"{cmd}: error: Unable to contact slurm controller", file=sys.stderr)
        return 1
    return {"sbatch": sbatch, "squeue": squeue, "sacct": sacct, "scancel": scancel}[cmd](args)


if __name__ == "__main__":
    sys.exit(main())
