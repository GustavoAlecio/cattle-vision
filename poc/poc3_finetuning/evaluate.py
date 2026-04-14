"""
POC 3 — Avaliação do modelo fine-tuned vs baseline COCO

Compara métricas do modelo treinado contra o YOLOv8m COCO
no dataset de validação e no vídeo de teste.

Uso:
    python evaluate.py --model runs/detect/cattle_aerial/weights/best.pt --data dataset/data.yaml
    python evaluate.py --model runs/detect/cattle_aerial/weights/best.pt --test-image ../../data/images/teste.jpeg --ground-truth 7
"""

import argparse
from pathlib import Path

import cv2
from ultralytics import YOLO


COW_CLASS_ID = 19  # COCO cow class


def parse_args():
    parser = argparse.ArgumentParser(description="POC 3: Evaluate fine-tuned vs baseline")
    parser.add_argument("--model", type=str, required=True, help="Path to fine-tuned model")
    parser.add_argument("--baseline", type=str, default="yolov8m.pt", help="Baseline model (COCO)")
    parser.add_argument("--data", type=str, default=None, help="Path to data.yaml for val set evaluation")
    parser.add_argument("--test-image", type=str, default=None, help="Path to test image for side-by-side")
    parser.add_argument("--ground-truth", type=int, default=None, help="Real count in test image")
    parser.add_argument("--conf", type=float, default=0.25, help="Confidence threshold")
    parser.add_argument("--output-dir", type=str, default="output", help="Directory for results")
    return parser.parse_args()


def eval_on_dataset(model_path: str, data_path: str, name: str):
    """Run val on dataset and return metrics."""
    print(f"\nEvaluating {name}: {model_path}")
    model = YOLO(model_path)
    metrics = model.val(data=data_path, verbose=False)
    return {
        "mAP50": metrics.box.map50,
        "mAP50-95": metrics.box.map,
        "precision": metrics.box.mp,
        "recall": metrics.box.mr,
    }


def eval_on_image(model_path: str, image_path: str, conf: float, is_coco: bool = False):
    """Run detection on a single image and return count."""
    model = YOLO(model_path)
    results = model(image_path, conf=conf, verbose=False)

    count = 0
    for r in results:
        for box in r.boxes:
            if is_coco:
                if int(box.cls[0]) == COW_CLASS_ID:
                    count += 1
            else:
                count += 1  # fine-tuned model only has cattle class

    return count, results


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Evaluate on validation dataset
    if args.data:
        print("=" * 60)
        print("DATASET EVALUATION")
        print("=" * 60)

        finetuned = eval_on_dataset(args.model, args.data, "Fine-tuned")
        # Note: baseline COCO won't work directly on custom dataset
        # because class IDs differ, so we only show fine-tuned metrics

        print()
        print(f"  {'Metric':<15} {'Fine-tuned':>12}")
        print(f"  {'-'*15} {'-'*12}")
        print(f"  {'mAP@0.5':<15} {finetuned['mAP50']:>12.3f}")
        print(f"  {'mAP@0.5:0.95':<15} {finetuned['mAP50-95']:>12.3f}")
        print(f"  {'Precision':<15} {finetuned['precision']:>12.3f}")
        print(f"  {'Recall':<15} {finetuned['recall']:>12.3f}")

        print()
        if finetuned["mAP50"] >= 0.85 and finetuned["precision"] >= 0.90:
            print("  VERDICT: GO — mAP@0.5 ≥ 0.85 AND Precision ≥ 0.90")
        elif finetuned["mAP50"] >= 0.70:
            print("  VERDICT: PARTIAL — mAP decent but below target. More data or tuning needed")
        else:
            print("  VERDICT: NO-GO — mAP < 0.70. Investigate dataset quality or try different model")

    # Side-by-side on test image
    if args.test_image:
        print()
        print("=" * 60)
        print("IMAGE COMPARISON: Baseline vs Fine-tuned")
        print("=" * 60)

        baseline_count, baseline_results = eval_on_image(args.baseline, args.test_image, args.conf, is_coco=True)
        finetuned_count, finetuned_results = eval_on_image(args.model, args.test_image, args.conf, is_coco=False)

        print(f"\n  {'Model':<20} {'Detections':>12} {'Error':>10}")
        print(f"  {'-'*20} {'-'*12} {'-'*10}")

        if args.ground_truth:
            baseline_err = abs(baseline_count - args.ground_truth) / args.ground_truth * 100
            finetuned_err = abs(finetuned_count - args.ground_truth) / args.ground_truth * 100
            print(f"  {'Baseline (COCO)':<20} {baseline_count:>12} {baseline_err:>9.1f}%")
            print(f"  {'Fine-tuned':<20} {finetuned_count:>12} {finetuned_err:>9.1f}%")
            print(f"  {'Ground truth':<20} {args.ground_truth:>12}")
        else:
            print(f"  {'Baseline (COCO)':<20} {baseline_count:>12}")
            print(f"  {'Fine-tuned':<20} {finetuned_count:>12}")

        # Save annotated images
        baseline_img = baseline_results[0].plot()
        finetuned_img = finetuned_results[0].plot()
        cv2.imwrite(str(output_dir / "baseline_detected.jpg"), baseline_img)
        cv2.imwrite(str(output_dir / "finetuned_detected.jpg"), finetuned_img)
        print(f"\n  Saved: {output_dir}/baseline_detected.jpg")
        print(f"  Saved: {output_dir}/finetuned_detected.jpg")


if __name__ == "__main__":
    main()
