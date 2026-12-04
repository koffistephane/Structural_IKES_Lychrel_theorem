#!/usr/bin/env python3
"""Extend the finite protocol from B=500 to B=1000 and B=1500.

Three-digit and four-digit ranges are re-enumerated in full at each bound.
Five-digit seeds are continued from the complete B=500 candidate list: a seed
that already hit a palindrome by step 500 cannot become a candidate at a
higher bound, so retesting those 5842 seeds is the same set as a fresh scan
of 10000..99999.

The B=500 files in ``results/`` are left in place. New tables go to
``results/b1000/`` and ``results/b1500/``. Five-digit component counts are
not recomputed here; they stay the exploratory, window-dependent figure.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lychrel_signature.classification import (  # noqa: E402
    export_candidate_list,
    export_signature_table,
    group_by_signature,
    refine_candidates_to_bound,
    signature_statistics,
)
from lychrel_signature.families import (  # noqa: E402
    DEFAULT_4D_FAMILY_SEEDS,
    classify_signature_family,
)
from lychrel_signature.io_utils import bound_results_dir, results_dir, write_json  # noqa: E402

EXTENDED_BOUNDS = (1000, 1500)


def _write_width_summary(
    width: int,
    max_iter: int,
    candidates: list[int],
    rows: list[dict],
    extra: dict | None = None,
) -> None:
    out = bound_results_dir(max_iter)
    tag = f"{width}d"
    export_candidate_list(candidates, out / f"candidates_{tag}.csv")
    export_signature_table(rows, out / f"signatures_{tag}.csv", include_candidate_list=width < 5)
    summary = {
        "width": width,
        "max_iter": max_iter,
        "test_after_first_step": True,
        "candidate_count": len(candidates),
        "signature_count": len(rows),
        "all_pure": all(r["is_pure"] for r in rows) if rows else True,
        "signatures": {
            " ".join(map(str, r["signature"])): r["candidate_count"] for r in rows
        },
    }
    if extra:
        summary.update(extra)
    write_json(summary, out / f"summary_{tag}.json")
    print(
        f"  width {width}, B={max_iter}: {len(candidates)} candidates, "
        f"{len(rows)} signatures, all_pure={summary['all_pure']}"
    )


def _collect(rows: list[dict]) -> list[int]:
    return sorted(n for row in rows for n in row["candidates"])


def _run_3d(max_iter: int) -> dict:
    print(f"Enumerating 3-digit integers at B={max_iter} ...")
    start, stop, width = 100, 1000, 3
    rows = signature_statistics(start, stop, width, max_iter=max_iter)
    candidates = _collect(rows)
    _write_width_summary(width, max_iter, candidates, rows)
    return {
        "candidate_count": len(candidates),
        "signature_count": len(rows),
        "all_pure": all(r["is_pure"] for r in rows),
    }


def _run_4d(max_iter: int) -> dict:
    print(f"Enumerating 4-digit integers at B={max_iter} ...")
    start, stop, width = 1000, 10000, 4
    rows = signature_statistics(start, stop, width, max_iter=max_iter)
    candidates = _collect(rows)
    family_counts = {g: 0 for g in DEFAULT_4D_FAMILY_SEEDS}
    unclassified: list[str] = []
    for r in rows:
        fam = classify_signature_family(
            r["signature"],
            width=width,
            seeds=DEFAULT_4D_FAMILY_SEEDS,
            max_follow=max_iter,
        )
        if fam is None:
            unclassified.append(" ".join(map(str, r["signature"])))
            continue
        family_counts[fam["family_seed"]] += r["candidate_count"]
    _write_width_summary(
        width,
        max_iter,
        candidates,
        rows,
        extra={
            "family_candidate_counts": {str(k): v for k, v in family_counts.items()},
            "unclassified_signatures": unclassified,
        },
    )
    return {
        "candidate_count": len(candidates),
        "signature_count": len(rows),
        "all_pure": all(r["is_pure"] for r in rows),
        "family_candidate_counts": {str(k): v for k, v in family_counts.items()},
        "unclassified_signatures": unclassified,
    }


def _load_baseline_candidates(width: int) -> list[int]:
    path = results_dir() / f"candidates_{width}d.csv"
    with path.open(newline="", encoding="utf-8") as f:
        return [int(row["n"]) for row in csv.DictReader(f)]


def _load_baseline_signature_rows(width: int) -> list[dict]:
    path = results_dir() / f"signatures_{width}d.csv"
    rows = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sig = tuple(int(part) for part in row["signature"].split())
            rows.append(
                {
                    "signature": sig,
                    "total_with_signature": int(row["total_with_signature"]),
                    "canonical_node": int(row["canonical_node"]),
                    "R0": row["R0"],
                    "baseline_count": int(row["candidate_count"]),
                }
            )
    return rows


def _run_5d_from_baseline(max_iter: int, kept: list[int]) -> dict:
    print(f"Regrouping 5-digit survivors at B={max_iter} ...")
    width = 5
    groups = group_by_signature(kept, width=width)
    baseline = {r["signature"]: r for r in _load_baseline_signature_rows(width)}
    rows = []
    for sig, nums in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        base = baseline[sig]
        nums_sorted = sorted(nums)
        total = base["total_with_signature"]
        rows.append(
            {
                "signature": sig,
                "candidates": nums_sorted,
                "candidate_count": len(nums_sorted),
                "total_with_signature": total,
                "is_pure": len(nums_sorted) == total,
                "canonical_node": base["canonical_node"],
                "R0": base["R0"],
            }
        )
    _write_width_summary(width, max_iter, kept, rows)
    return {
        "candidate_count": len(kept),
        "signature_count": len(rows),
        "all_pure": all(r["is_pure"] for r in rows),
        "method": "continuation of the complete B=500 candidate list",
    }


def _continue_five_digit(bounds: tuple[int, ...]) -> dict[int, list[int]]:
    baseline = _load_baseline_candidates(5)
    highest = max(bounds)
    print(
        f"Continuing {len(baseline)} five-digit B=500 candidates up to B={highest} ..."
    )
    kept_by_bound: dict[int, list[int]] = {b: [] for b in bounds}
    dropped_by_bound: dict[int, list[dict[str, int]]] = {b: [] for b in bounds}
    # One orbit per seed, out to the highest bound, then slice at each bound.
    kept_highest, dropped_highest = refine_candidates_to_bound(
        baseline, highest, progress_every=200
    )
    dropped_step = {item["n"]: item["palindrome_step"] for item in dropped_highest}
    for n in baseline:
        step = dropped_step.get(n)
        for b in bounds:
            if step is None or step > b:
                kept_by_bound[b].append(n)
            else:
                dropped_by_bound[b].append({"n": n, "palindrome_step": step})
    for b in bounds:
        out = bound_results_dir(b)
        write_json(
            {
                "width": 5,
                "max_iter": b,
                "baseline_bound": 500,
                "baseline_count": len(baseline),
                "dropped_count": len(dropped_by_bound[b]),
                "dropped": dropped_by_bound[b],
            },
            out / "dropped_5d.json",
        )
        print(f"  B={b}: kept {len(kept_by_bound[b])}, dropped {len(dropped_by_bound[b])}")
    # Silence unused name; kept_highest is the B=highest slice already stored.
    assert kept_highest == kept_by_bound[highest]
    return kept_by_bound


def main() -> None:
    comparison: dict = {
        "baseline_bound": 500,
        "extended_bounds": list(EXTENDED_BOUNDS),
        "protocol": "test_after_first_step=True",
        "widths": {},
    }
    for bound in EXTENDED_BOUNDS:
        comparison["widths"].setdefault("3", {})[str(bound)] = _run_3d(bound)
        comparison["widths"].setdefault("4", {})[str(bound)] = _run_4d(bound)

    kept_by_bound = _continue_five_digit(EXTENDED_BOUNDS)
    for bound, kept in kept_by_bound.items():
        comparison["widths"].setdefault("5", {})[str(bound)] = _run_5d_from_baseline(
            bound, kept
        )

    # Record the preprint counts next to the extension so the three bounds sit together.
    comparison["widths"]["3"]["500"] = {"candidate_count": 13, "signature_count": 3}
    comparison["widths"]["4"]["500"] = {"candidate_count": 236, "signature_count": 12}
    comparison["widths"]["5"]["500"] = {"candidate_count": 5842, "signature_count": 248}
    write_json(comparison, results_dir() / "bound_extension.json")
    print(f"Wrote {results_dir() / 'bound_extension.json'}")


if __name__ == "__main__":
    main()
