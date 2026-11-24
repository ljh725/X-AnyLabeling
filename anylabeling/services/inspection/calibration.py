"""Measure declared sample pairs for Inspector threshold calibration."""

import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

from .engine import RuleEngine
from .pair_geometry import pair_metrics, rectangles
from .pair_rules import (
    calibration_cut_points,
    duplicate_evidence,
    pair_kind,
    relation_evidence,
)
from .rules import Annotation


def _sample_boxes(manifest, entry, cached_files):
    filename = entry["annotation"]
    path = (manifest.parent / filename).resolve()
    indices = entry["shape_indices"]
    if not (
        isinstance(indices, list)
        and len(indices) == 2
        and all(type(index) is int and index >= 0 for index in indices)
        and indices[0] != indices[1]
    ):
        raise ValueError(f"{filename} 须指定两个不同的非负对象索引")
    if path not in cached_files:
        annotation = Annotation.from_json(path.read_bytes())
        if annotation.parse_error:
            raise ValueError(f"{filename} 无法解析：{annotation.parse_error}")
        cached_files[path] = {
            box.ref.shape_index: box for box in rectangles(annotation)
        }
    boxes = cached_files[path]
    if any(index not in boxes for index in indices):
        raise ValueError(f"{filename} 的对象索引 {indices} 必须指向有效矩形")
    return boxes[indices[0]], boxes[indices[1]]


def _sample_rows(manifest, entries, duplicate, relation):
    cached_files = {}
    relations = set(duplicate["mutex_pairs"])
    for entry in entries:
        first, second = _sample_boxes(manifest, entry, cached_files)
        metrics = pair_metrics(first, second)
        kind = pair_kind(first, second, duplicate["compare_scope"], relations)
        formal = duplicate_evidence(
            first, second, duplicate, kind, mode="formal", metrics=metrics
        )
        provisional = duplicate_evidence(
            first, second, duplicate, kind, mode="provisional", metrics=metrics
        )
        mutex = pair_kind(first, second, "mutex_pairs", relations) == "mutex"
        yield {
            "case": entry["case"],
            "annotation": entry["annotation"],
            "shape_indices": entry["shape_indices"],
            "labels": [first.ref.label, second.ref.label],
            "bounds": [first.bounds, second.bounds],
            "metrics": metrics,
            "formal_branches": [branch.name for branch in formal],
            "provisional_branches": [branch.name for branch in provisional],
            "category_relation": mutex
            and bool(relation_evidence(metrics["smaller_coverage"], relation)),
        }


def _distributions(samples):
    cases = {}
    for sample in samples:
        case = cases.setdefault(sample["case"], {})
        for name, value in sample["metrics"].items():
            case.setdefault(name, []).append(value)
    return {
        case: {
            metric: {
                "count": len(values),
                "min": min(values),
                "median": median(values),
                "max": max(values),
            }
            for metric, values in fields.items()
        }
        for case, fields in cases.items()
    }


def _calibration_data(manifest):
    payload = json.loads(manifest.read_text(encoding="utf-8-sig"))
    entries = payload.get("samples")
    if not isinstance(entries, list) or not entries:
        raise ValueError("校准清单须包含至少一个样本")
    engine = RuleEngine(
        settings={"duplicate_boxes": {}, "category_relation": {}}
        | payload.get("settings", {}),
        shared_settings=payload.get("shared_settings"),
    )
    params = {rule.id: rule.params for rule in engine.rules}
    duplicate, relation = (
        params["duplicate_boxes"],
        params["category_relation"],
    )
    samples = list(_sample_rows(manifest, entries, duplicate, relation))
    return {
        "sample_count": len(samples),
        "mutex_pairs": duplicate["mutex_pairs"],
        "cut_points": calibration_cut_points(duplicate, relation),
        "distributions": _distributions(samples),
        "samples": samples,
    }


def write_calibration_report(manifest, output):
    """Write measurements and current cut points for the requested samples."""
    report = _calibration_data(Path(manifest))
    content = (
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        + "\n"
    )
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(
        dir=output.parent, mode="w", encoding="utf-8", delete=False
    )
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(content)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return output


def main(argv=None):
    """Run Inspector's sample calibration from a JSON manifest."""
    parser = argparse.ArgumentParser(description="生成 Inspector 重框校准数据")
    parser.add_argument(
        "--samples", type=Path, required=True, help="校准样本 JSON 清单"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/inspector-threshold-calibration.json"),
        help="校准报告输出路径",
    )
    args = parser.parse_args(argv)
    print(write_calibration_report(args.samples, args.output))


if __name__ == "__main__":
    main()
