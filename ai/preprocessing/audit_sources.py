"""Audit source/class coverage, cross-source exact duplicates, and source diversity.

Computes per-source and per-class image counts, detects exact decoded-pixel
duplicates across all registered sources, identifies single-source classes, and
fails loudly if any audited defect class has fewer than N independent sources.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

PREPROCESSING_DIR = Path(__file__).resolve().parent
if str(PREPROCESSING_DIR) not in sys.path:
    sys.path.insert(0, str(PREPROCESSING_DIR))

from build_dataset import (
    NAMES,
    ROOT,
    SOURCE_REGISTRY,
    inspect_record,
    parse_mvtec_cli_overrides,
    scan_sources,
)

RESERVED_UNMAPPED = ("aitex_unmapped", "tilda_unmapped")
DEFAULT_AUDITED_CLASSES = tuple(c for c in NAMES if c not in RESERVED_UNMAPPED)


class SourceDiversityError(RuntimeError):
    """Raised when one or more audited classes lack the minimum independent sources."""


def _record_defect_classes(record: dict[str, Any]) -> set[str]:
    """Extract semantic defect class names contributed by one source record."""
    if record.get("track") != "multiclass" or record.get("detector_excluded", False):
        return set()
    if record.get("classes"):
        return {NAMES[int(c)] for c in record["classes"] if 0 <= int(c) < len(NAMES)}
    cls_field = str(record.get("class_name", ""))
    if not cls_field or cls_field in ("normal", "excluded"):
        return set()
    return {part for part in cls_field.split("+") if part in NAMES}


def audit_records(
    records: list[dict[str, Any]],
    *,
    min_sources: int = 2,
    audited_classes: tuple[str, ...] = DEFAULT_AUDITED_CLASSES,
    exclude_weak_detector: bool = True,
) -> dict[str, Any]:
    """Summarize counts, global pixel duplicates, and independent source counts."""
    if min_sources < 1:
        raise ValueError("min_sources must be >= 1")
    unknown = [c for c in audited_classes if c not in NAMES]
    if unknown:
        raise ValueError(f"Unknown audited class names: {unknown}")

    per_source: dict[str, dict[str, Any]] = {}
    for source in sorted({str(r["source"]) for r in records}):
        subset = [r for r in records if r["source"] == source]
        class_counts: Counter[str] = Counter()
        for r in subset:
            defects = _record_defect_classes(r)
            if defects:
                for cls_name in defects:
                    class_counts[cls_name] += 1
            else:
                class_counts[str(r.get("class_name", "unknown"))] += 1
        per_source[source] = {
            "total_images": len(subset),
            "annotation_kinds": dict(
                Counter(str(r.get("annotation_kind")) for r in subset)
            ),
            "detector_excluded": sum(
                bool(r.get("detector_excluded", False)) for r in subset
            ),
            "class_image_counts": dict(sorted(class_counts.items())),
        }

    # Global exact-duplicate detection across ALL sources using decoded pixel_sha256
    by_pixel_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        if "pixel_sha256" not in r:
            raise KeyError(f"Record missing pixel_sha256: {r.get('raw', r.get('id'))}")
        by_pixel_hash[str(r["pixel_sha256"])].append(r)

    within_source_dups = []
    cross_source_dups = []
    label_conflicts = []
    for pixel_hash, group in sorted(by_pixel_hash.items()):
        if len(group) <= 1:
            continue
        sources_in_group = sorted({str(r["source"]) for r in group})
        entry = {
            "pixel_sha256": pixel_hash,
            "count": len(group),
            "sources": sources_in_group,
            "samples": [
                {
                    "source": r["source"],
                    "raw": r.get("raw"),
                    "class_name": r.get("class_name"),
                    "track": r.get("track"),
                }
                for r in group
            ],
        }
        if len(sources_in_group) > 1:
            cross_source_dups.append(entry)
        else:
            within_source_dups.append(entry)
        distinct_labels = {
            (r.get("track"), r.get("class_name"))
            for r in group
            if not r.get("detector_excluded", False)
        }
        if len(distinct_labels) > 1:
            label_conflicts.append(entry)

    # Per-class detector coverage & independent source counting.
    # If the exact same decoded pixel_sha256 appears in multiple sources, credit
    # only the minimum source name so copied images cannot masquerade as
    # independent sources.
    per_class: dict[str, dict[str, Any]] = {}
    single_source_classes: dict[str, list[str]] = {}
    zero_source_classes: list[str] = []
    insufficient_source_classes: dict[str, dict[str, Any]] = {}

    for cls_name in NAMES:
        eligible = []
        for r in records:
            if r.get("detector_excluded", False):
                continue
            if r.get("annotation_kind") == "classification_only":
                continue
            if exclude_weak_detector and r.get("annotation_kind") == "weak_full_image":
                continue
            if cls_name in _record_defect_classes(r):
                eligible.append(r)

        by_src_counts = Counter(str(r["source"]) for r in eligible)
        independent_source_names = sorted(
            {
                min(
                    str(member["source"])
                    for member in by_pixel_hash[str(r["pixel_sha256"])]
                    if cls_name in _record_defect_classes(member)
                )
                for r in eligible
            }
        )

        per_class[cls_name] = {
            "detector_images": len(eligible),
            "unique_pixel_hashes": len({r["pixel_sha256"] for r in eligible}),
            "source_image_counts": dict(sorted(by_src_counts.items())),
            "independent_sources": independent_source_names,
            "independent_source_count": len(independent_source_names),
        }

        if cls_name in audited_classes:
            n_ind = len(independent_source_names)
            if n_ind == 0:
                zero_source_classes.append(cls_name)
            elif n_ind == 1:
                single_source_classes[cls_name] = independent_source_names
            if n_ind < min_sources:
                insufficient_source_classes[cls_name] = {
                    "required_min_sources": min_sources,
                    "independent_source_count": n_ind,
                    "independent_sources": independent_source_names,
                    "detector_images": len(eligible),
                }

    return {
        "total_records": len(records),
        "unique_pixel_hashes": len(by_pixel_hash),
        "settings": {
            "min_sources": min_sources,
            "audited_classes": list(audited_classes),
            "exclude_weak_detector": exclude_weak_detector,
        },
        "per_source": per_source,
        "per_class_detector": per_class,
        "duplicates": {
            "duplicate_groups_total": len(within_source_dups) + len(cross_source_dups),
            "duplicate_extra_images_total": sum(
                len(g) - 1 for g in by_pixel_hash.values() if len(g) > 1
            ),
            "within_source_duplicate_groups": len(within_source_dups),
            "cross_source_duplicate_groups": len(cross_source_dups),
            "cross_source_details": cross_source_dups,
            "within_source_details": within_source_dups,
            "label_conflicts": label_conflicts,
        },
        "source_diversity": {
            "min_sources": min_sources,
            "zero_source_classes": zero_source_classes,
            "single_source_classes": single_source_classes,
            "insufficient_source_classes": insufficient_source_classes,
            "passed": len(insufficient_source_classes) == 0,
        },
    }


def enforce_source_diversity(report: dict[str, Any]) -> None:
    """Fail loudly when any audited class has fewer than min_sources sources."""
    failing = report["source_diversity"]["insufficient_source_classes"]
    if failing:
        min_src = report["source_diversity"]["min_sources"]
        details = ", ".join(
            f"{cls}={info['independent_source_count']} ({info['independent_sources']})"
            for cls, info in sorted(failing.items())
        )
        raise SourceDiversityError(
            f"Classes below minimum {min_src} independent sources: {details}"
        )


def load_or_scan_records(
    *,
    raw: Path | None = None,
    source_manifest: Path | None = None,
    workers: int = 8,
    mvtec_overrides: dict[str, str | None] | None = None,
    source_registry: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Read pre-hashed source-manifest.jsonl or decode/hash raw datasets directly."""
    if source_manifest is not None:
        return [
            json.loads(line)
            for line in source_manifest.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    if raw is None:
        raise ValueError("Provide either raw directory or source_manifest path")
    scanned = scan_sources(
        raw.resolve(),
        mvtec_overrides=mvtec_overrides,
        source_registry=source_registry,
    )
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(inspect_record, scanned))


def main() -> None:
    """CLI entry point; writes optional JSON report before failing on low diversity."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "raw")
    parser.add_argument(
        "--source-manifest",
        type=Path,
        default=None,
        help="Optional existing source-manifest.jsonl to audit without re-decoding raw files.",
    )
    parser.add_argument("--min-sources", type=int, default=2)
    parser.add_argument(
        "--classes",
        nargs="*",
        default=None,
        help="Optional subset of defect classes to enforce --min-sources against.",
    )
    parser.add_argument(
        "--include-weak",
        action="store_true",
        help="Count weak_full_image sources toward detector class coverage.",
    )
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--mvtec-map", action="append", default=[])
    parser.add_argument("--extra-sources", type=Path, default=None)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()

    overrides = parse_mvtec_cli_overrides(args.mvtec_map) or None
    registry = None
    if args.extra_sources is not None:
        registry = {
            **SOURCE_REGISTRY,
            **json.loads(args.extra_sources.read_text(encoding="utf-8")),
        }
    records = load_or_scan_records(
        raw=None if args.source_manifest else args.raw,
        source_manifest=args.source_manifest,
        workers=args.workers,
        mvtec_overrides=overrides,
        source_registry=registry,
    )
    audited = (
        tuple(args.classes) if args.classes is not None else DEFAULT_AUDITED_CLASSES
    )
    report = audit_records(
        records,
        min_sources=args.min_sources,
        audited_classes=audited,
        exclude_weak_detector=not args.include_weak,
    )
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    enforce_source_diversity(report)


if __name__ == "__main__":
    main()
