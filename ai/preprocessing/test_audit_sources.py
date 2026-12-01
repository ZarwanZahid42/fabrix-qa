"""Unit tests for cross-source duplicate detection and minimum-source enforcement."""

from __future__ import annotations

import unittest

from audit_sources import (
    SourceDiversityError,
    audit_records,
    enforce_source_diversity,
)


class AuditSourcesTests(unittest.TestCase):
    def test_counts_cross_source_duplicates_and_single_source_failure(self):
        records = [
            # hole has 2 genuinely distinct sources (tilda_400 + mvtec_ad)
            {
                "source": "tilda_400",
                "raw": "tilda/h1.tif",
                "track": "multiclass",
                "class_name": "hole",
                "annotation_kind": "yolo",
                "classes": [0],
                "pixel_sha256": "hash_hole_tilda",
            },
            {
                "source": "mvtec_ad",
                "raw": "mvtec/carpet/hole/0.png",
                "track": "multiclass",
                "class_name": "hole",
                "annotation_kind": "mask",
                "classes": [0],
                "pixel_sha256": "hash_hole_mvtec",
            },
            # stain appears in 2 source folders, BUT shares identical pixel_sha256!
            # Cross-source exact duplicate must NOT count as 2 independent sources.
            {
                "source": "tilda_400",
                "raw": "tilda/s1.tif",
                "track": "multiclass",
                "class_name": "stain",
                "annotation_kind": "yolo",
                "classes": [2],
                "pixel_sha256": "hash_copied_stain",
            },
            {
                "source": "copied_stain_source",
                "raw": "copy/s1.png",
                "track": "multiclass",
                "class_name": "stain",
                "annotation_kind": "mask",
                "classes": [2],
                "pixel_sha256": "hash_copied_stain",
            },
            # crease comes from only 1 source (aitex), with a within-source duplicate
            {
                "source": "aitex",
                "raw": "aitex/c1.png",
                "track": "multiclass",
                "class_name": "crease",
                "annotation_kind": "mask",
                "classes": [4],
                "pixel_sha256": "hash_crease_1",
            },
            {
                "source": "aitex",
                "raw": "aitex/c1_dup.png",
                "track": "multiclass",
                "class_name": "crease",
                "annotation_kind": "mask",
                "classes": [4],
                "pixel_sha256": "hash_crease_1",
            },
            # rmshashi weak_full_image excluded from detector count by default
            {
                "source": "rmshashi_fabric_defect",
                "raw": "rmshashi/hole/0.jpg",
                "track": "multiclass",
                "class_name": "hole",
                "annotation_kind": "weak_full_image",
                "classes": [0],
                "pixel_sha256": "hash_rmshashi_weak",
            },
            # ZJU anomaly record included in global duplicate check, not semantic classes
            {
                "source": "zju_leaper",
                "raw": "zju/0.jpg",
                "track": "anomaly",
                "class_name": "normal",
                "annotation_kind": "normal",
                "classes": [],
                "pixel_sha256": "hash_zju_normal",
            },
        ]

        report = audit_records(
            records,
            min_sources=2,
            audited_classes=("hole", "stain", "crease", "pattern_break"),
        )
        self.assertEqual(report["duplicates"]["within_source_duplicate_groups"], 1)
        self.assertEqual(report["duplicates"]["cross_source_duplicate_groups"], 1)
        self.assertEqual(report["duplicates"]["duplicate_extra_images_total"], 2)

        # hole has 2 independent localized sources (rmshashi weak excluded)
        self.assertEqual(
            report["per_class_detector"]["hole"]["independent_source_count"], 2
        )
        self.assertEqual(report["per_class_detector"]["hole"]["detector_images"], 2)

        # stain copied across 2 sources collapses to 1 independent source!
        self.assertEqual(
            report["per_class_detector"]["stain"]["independent_source_count"], 1
        )
        self.assertIn("stain", report["source_diversity"]["single_source_classes"])
        self.assertIn("crease", report["source_diversity"]["single_source_classes"])
        self.assertIn(
            "pattern_break", report["source_diversity"]["zero_source_classes"]
        )
        self.assertFalse(report["source_diversity"]["passed"])

        with self.assertRaises(SourceDiversityError):
            enforce_source_diversity(report)

        # Passes when auditing only classes that satisfy N=2
        passing = audit_records(records, min_sources=2, audited_classes=("hole",))
        self.assertTrue(passing["source_diversity"]["passed"])
        enforce_source_diversity(passing)


if __name__ == "__main__":
    unittest.main()
