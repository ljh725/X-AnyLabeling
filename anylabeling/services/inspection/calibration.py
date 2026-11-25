"""Measure declared sample pairs for Inspector threshold calibration."""

import argparse
import json
from pathlib import Path, PureWindowsPath
from statistics import median
from tempfile import NamedTemporaryFile

from .engine import RuleEngine
from .pair_geometry import pair_metrics, rectangles, top_alignment_metrics
from .pair_rules import (
    calibration_cut_points,
    duplicate_evidence,
    pair_kind,
    relation_evidence,
)
from .rules import Annotation


def _sample_path(root, filename, *, restricted):
    if not isinstance(filename, str) or not filename:
        raise ValueError("样本路径须为非空文本")
    path = Path(filename.replace("\\", "/"))
    if restricted and (path.anchor or PureWindowsPath(filename).drive):
        raise ValueError(f"{filename} 须为项目根目录内的相对路径")
    resolved = (root / path).resolve()
    if restricted and not resolved.is_relative_to(root):
        raise ValueError(f"{filename} 须为项目根目录内的相对路径")
    return resolved


def _verify_sample_image(root, entry, label_path, declared, *, restricted):
    filename = entry.get("image")
    directory = entry.get("image_dir")
    if directory is not None and (filename is None or not restricted):
        raise ValueError("指定 image_dir 时必须提供 image 和 --dataset-root")
    if filename is None:
        return
    image = _sample_path(root, filename, restricted=restricted)
    if not isinstance(declared, str) or not declared:
        raise ValueError(f"{filename} 对应的标注缺少 imagePath")
    if directory is None:
        expected = (label_path.parent / declared.replace("\\", "/")).resolve()
    else:
        image_dir = _sample_path(root, directory, restricted=True)
        expected = _sample_path(image_dir, declared, restricted=True)
    if image != expected:
        raise ValueError(f"{filename} 与标注 imagePath 不一致")
    if not image.is_file():
        raise ValueError(f"{filename} 对应的原图不存在")


def _sample_boxes(root, entry, cached_files, *, restricted):
    filename = entry["annotation"]
    path = _sample_path(root, filename, restricted=restricted)
    indices = entry["shape_indices"]
    if not (
        isinstance(indices, list)
        and len(indices) == 2
        and all(type(index) is int and index >= 0 for index in indices)
        and indices[0] != indices[1]
    ):
        raise ValueError(f"{filename} 须指定两个不同的非负对象索引")
    if path not in cached_files:
        try:
            annotation = Annotation.from_json(path.read_bytes())
        except OSError as exc:
            raise ValueError(f"{filename} 无法读取：{exc.strerror}") from exc
        if annotation.parse_error:
            raise ValueError(f"{filename} 无法解析：{annotation.parse_error}")
        document = (
            annotation.document
            if isinstance(annotation.document, dict)
            else {}
        )
        cached_files[path] = (
            document.get("imagePath"),
            {box.ref.shape_index: box for box in rectangles(annotation)},
        )
    image_path, boxes = cached_files[path]
    _verify_sample_image(root, entry, path, image_path, restricted=restricted)
    if any(index not in boxes for index in indices):
        raise ValueError(f"{filename} 的对象索引 {indices} 必须指向有效矩形")
    return boxes[indices[0]], boxes[indices[1]]


def _sample_rows(root, entries, duplicate, relation, *, restricted):
    cached_files = {}
    relations = set(duplicate["mutex_pairs"])
    for entry in entries:
        first, second = _sample_boxes(
            root, entry, cached_files, restricted=restricted
        )
        metrics = pair_metrics(first, second) | top_alignment_metrics(
            first, second
        )
        kind = pair_kind(first, second, duplicate["compare_scope"], relations)
        formal = duplicate_evidence(
            first, second, duplicate, kind, mode="formal", metrics=metrics
        )
        provisional = duplicate_evidence(
            first, second, duplicate, kind, mode="provisional", metrics=metrics
        )
        mutex = pair_kind(first, second, "mutex_pairs", relations) == "mutex"
        row = {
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
        if "image" in entry:
            row["image"] = entry["image"]
        yield row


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


def _calibration_data(manifest, dataset_root):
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
    root = Path(dataset_root or manifest.parent).resolve()
    samples = list(
        _sample_rows(
            root,
            entries,
            duplicate,
            relation,
            restricted=dataset_root is not None,
        )
    )
    return {
        "sample_count": len(samples),
        "mutex_pairs": duplicate["mutex_pairs"],
        "cut_points": calibration_cut_points(duplicate, relation),
        "distributions": _distributions(samples),
        "samples": samples,
    }


def write_calibration_report(manifest, output, *, dataset_root=None):
    """Write measurements for samples beside the manifest or under a project."""
    report = _calibration_data(Path(manifest), dataset_root)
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
        "--dataset-root",
        type=Path,
        help="清单内标注和图片相对路径的项目根目录",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/inspector-threshold-calibration.json"),
        help="校准报告输出路径",
    )
    args = parser.parse_args(argv)
    print(
        write_calibration_report(
            args.samples, args.output, dataset_root=args.dataset_root
        )
    )


if __name__ == "__main__":
    main()
