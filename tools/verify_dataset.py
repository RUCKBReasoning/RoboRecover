"""Validate the test set without importing a simulator."""
from pathlib import Path
import csv
import hashlib
import json
import zipfile

root = Path(__file__).resolve().parents[1]


def check(f, h):
    if hashlib.sha256(f.read_bytes()).hexdigest() != h:
        raise ValueError(f"Checksum mismatch: {f}")


def main():
    with (root / "index.csv").open() as f:
        entries = list(csv.DictReader(f))
    index = {(r["platform"], int(r["index"])): r for r in entries}
    digests = json.loads((root / "metadata" / "snapshot-sha256.json").read_text())
    if len(entries) != 400 or len(index) != 400 or len(digests) != 800:
        raise ValueError("Incomplete test set")
    for f, h in digests.items():
        check(root / f, h)
    plans = 0
    for plat, folder, prefix in [
        ("libero", "snapshots/libero", "lb"),
        ("robotwin", "snapshots/robotwin", "rt"),
    ]:
        with (root / "splits" / f"{plat}_test.csv").open() as f:
            rows = list(csv.DictReader(f))
        if len(rows) != 200 or len({r["sample_id"] for r in rows}) != 200:
            raise ValueError("Invalid split")
        for i, r in enumerate(rows):
            check(root / "scenarios" / r["path"], r["sha256"])
            base = root / folder / f"{prefix}{i:03d}"
            row = index[plat, i]
            snapshot = base.with_suffix(".npz").relative_to(root).as_posix()
            metadata = base.with_suffix(".json").relative_to(root).as_posix()
            if (
                row["sample_id"] != r["sample_id"]
                or row["scenario"] != "scenarios/" + r["path"]
                or row["snapshot"] != snapshot
                or row["metadata"] != metadata
                or metadata not in digests
                or row["scenario_sha256"] != r["sha256"]
                or row["snapshot_sha256"] != digests[snapshot]
                or row["replay_prefix_steps"] != r["replay_prefix_steps"]
            ):
                raise ValueError(f"Index mismatch for {plat} {i}")
            meta = json.loads(base.with_suffix(".json").read_text())
            if (
                meta["id"] != r["sample_id"]
                or meta["steps"] != int(r["replay_prefix_steps"])
                or meta["done"]
            ):
                raise ValueError(f"Incorrect scene {i}")
            with zipfile.ZipFile(base.with_suffix(".npz")) as z:
                if plat == "robotwin":
                    scenario = json.loads((root / row["scenario"]).read_text())
                    needs_plan = scenario.get("action_type") == "ee"
                    fields = {
                        f"{side}_{field}.npy"
                        for side in ("left", "right")
                        for field in ("offsets", "position", "velocity")
                    }
                    present = fields.intersection(z.namelist())
                    if present != (fields if needs_plan else set()) or bool(
                        meta.get("joint_plan")
                    ) != needs_plan:
                        raise ValueError(f"Unexpected or incomplete joint plan for {i}")
                    plans += int(needs_plan)
                if z.testzip() is not None:
                    raise ValueError(f"Corrupt snapshot {i}")
        print(plat, "200/200")
    if plans != 24:
        raise ValueError(f"Expected 24 recorded joint plans, found {plans}")


if __name__ == "__main__":
    main()
