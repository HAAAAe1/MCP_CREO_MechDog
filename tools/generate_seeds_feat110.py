"""Generate and verify five_straight, seven_smooth, and eight_smooth Blend seeds on Creo 10 (FEAT-110)."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

from creo_mechdog import bridge, seeds
from creo_mechdog import generic_bridge as general


def wait_job(job_id: str, timeout: float = 240.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = bridge.get_job(job_id, detail="compact")
        if job["status"] in ("succeeded", "failed", "cancelled", "unknown_outcome"):
            job_json = bridge.ROOT / "jobs" / job_id / "job.json"
            if job_json.is_file():
                return json.loads(job_json.read_text(encoding="utf-8"))
            return job
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} timed out")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_seed(name: str, count: int, interpolation: str, run_tag: str) -> dict:
    ops = []
    labels = []
    for i in range(count):
        lbl = f"s{i}"
        labels.append(lbl)
        # Slightly varying rectangles along Z so every section is non-degenerate
        half = 20.0 - 0.8 * i
        ops.append(
            {
                "op": "sketch",
                "label": lbl,
                "plane": "XY",
                "offset": float(i * 15.0),
                "entities": [
                    {
                        "type": "rectangle",
                        "name": f"r{i}",
                        "min": [-half, -half * 0.6],
                        "max": [half, half * 0.6],
                    }
                ],
            }
        )
    ops.append(
        {
            "op": "loft",
            "label": "seed_blend",
            "sections": labels,
            "interpolation": interpolation,
        }
    )
    sub = general.submit(ops, model_name=f"sd_{name[:10]}_{run_tag}", response_detail="compact")
    job = wait_job(sub["job_id"])
    assert job["status"] == "succeeded", f"{name} creation failed: {json.dumps(job, indent=2)}"
    res = job["result"]
    assert res["saved_file_reloaded_and_verified"] is True
    loft_op = [op for op in res["operations"] if op.get("op") == "loft"][0]
    feat_id = int(loft_op["feature_id"])
    src_part = Path(res["part_file"])
    assert src_part.is_file(), f"Missing part file: {src_part}"

    dest_dir = bridge.ROOT / "seed_library" / "seeds" / name
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_file = dest_dir / f"mechdog_{name}_reference.prt.1"
    shutil.copy2(src_part, dest_file)
    digest = sha256_file(dest_file)

    val_dir = bridge.ROOT / "seed_library" / "validation"
    val_dir.mkdir(parents=True, exist_ok=True)
    val_rel = f"validation/validation_{name}.json"
    val_report = {
        "seed_name": name,
        "section_count": count,
        "interpolation": interpolation,
        "seed_feature_id": feat_id,
        "sha256": digest,
        "creo_release_numeric": res.get("creo_release_numeric"),
        "source_job_id": sub["job_id"],
        "saved_file_reloaded_and_verified": True,
        "volume_mm3": (res.get("inspection") or res.get("inspection_summary") or {}).get(
            "volume_mm3"
        ),
    }
    (bridge.ROOT / "seed_library" / val_rel).write_text(
        json.dumps(val_report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[BUILT] {name}: feature_id={feat_id}, sha256={digest[:16]}..., file={dest_file.name}")
    return {
        "name": name,
        "section_count": count,
        "interpolation": interpolation,
        "seed_feature_id": feat_id,
        "sha256": digest,
        "relative_path": f"seeds/{name}/{dest_file.name}",
        "units": "mm",
        "validation_report": val_rel,
    }


def main() -> None:
    run_tag = str(int(time.time()) % 100000)
    manifest_path = bridge.ROOT / "seed_library" / "seed_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing = {s["name"]: s for s in manifest["seeds"]}

    specs = [
        ("five_straight", 5, "straight"),
        ("seven_smooth", 7, "smooth"),
        ("eight_smooth", 8, "smooth"),
    ]
    if "--verify-only" not in sys.argv:
        for name, count, interp in specs:
            entry = build_seed(name, count, interp, run_tag)
            existing[name] = entry

        manifest["seeds"] = list(existing.values())
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print("[UPDATED] seed_library/seed_manifest.json with", len(manifest["seeds"]), "seeds")

    installed = seeds.install_seed_library()
    print("[INSTALLED] seed_registry refreshed, seed_count =", len(installed.get("seeds", [])))

    # Verify all 3 new seeds via callback-free creo_new_loft_part!
    for name, count, interp in specs:
        sections = []
        for i in range(count):
            r = 15.0 + 3.0 * (1.0 - abs(i - (count - 1) / 2.0) / max(1.0, (count - 1) / 2.0))
            sections.append(
                {
                    "op": "sketch",
                    "label": f"v{i}",
                    "plane": "XY",
                    "offset": float(i * 20.0),
                    "entities": [
                        {"type": "circle", "name": f"c{i}", "center": [0, 0], "radius": r}
                    ],
                }
            )
        sub = general.new_loft_part(
            None,
            None,
            sections,
            model_name=f"v_{name[:10]}_{run_tag}",
            interpolation=interp,
            response_detail="compact",
        )
        assert sub["seed_preflight"]["seed"]["name"] == name, sub["seed_preflight"]
        job = wait_job(sub["job_id"])
        assert job["status"] == "succeeded", (
            f"Rebind failed for {name}: {json.dumps(job, indent=2)}"
        )
        assert job["result"]["saved_file_reloaded_and_verified"] is True
        vol = (
            job["result"].get("inspection") or job["result"].get("inspection_summary") or {}
        ).get("volume_mm3")
        print(f"[VERIFIED REBIND] {name} ({count}/{interp}): vol={vol:.2f} mm3, reloaded=True")

    print("ALL 3 NEW SEEDS GENERATED AND VERIFIED!")


if __name__ == "__main__":
    main()
