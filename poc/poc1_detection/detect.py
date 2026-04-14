"""
POC 1 — Detecção de bovinos com YOLOv8 pré-treinado (COCO)

Pergunta: YOLOv8 detecta bovinos em vídeo aéreo sem fine-tuning?

Uso:
    python detect.py --input ../../data/videos/sample.mp4
    python detect.py --input ../../data/images/aerial_01.jpg
    python detect.py --input ../../data/images/ --conf 0.40
    python detect.py --input ../../data/videos/sample.mp4 --model yolov8m.pt --conf 0.25 --sample-rate 10
"""

import argparse
import csv
import time
from pathlib import Path

import cv2
from ultralytics import YOLO


# COCO class 19 = "cow"
COW_CLASS_ID = 19

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".wmv"}


def parse_args():
    parser = argparse.ArgumentParser(description="POC 1: Cattle detection from aerial video or images")
    parser.add_argument("--input", type=str, required=True, help="Path to video, image, or directory of images")
    parser.add_argument("--model", type=str, default="yolov8m.pt", help="YOLO model to use")
    parser.add_argument("--conf", type=float, default=0.25, help="Confidence threshold")
    parser.add_argument("--sample-rate", type=int, default=10, help="Process 1 every N frames (video only)")
    parser.add_argument("--output-dir", type=str, default="output", help="Directory for results")
    parser.add_argument("--save-frames", action="store_true", help="Save annotated frames/images")
    # Keep --video as alias for backwards compatibility
    parser.add_argument("--video", type=str, default=None, help="(deprecated) Use --input instead")
    return parser.parse_args()


def detect_image(model, image_path: Path, conf: float, output_dir: Path, save: bool):
    """Run detection on a single image. Returns (num_detections, avg_confidence, inference_ms)."""
    frame = cv2.imread(str(image_path))
    if frame is None:
        print(f"  SKIP: Cannot read {image_path.name}")
        return 0, 0.0, 0.0

    t0 = time.time()
    results = model(frame, conf=conf, verbose=False)
    inference_ms = (time.time() - t0) * 1000

    detections = []
    for r in results:
        for box in r.boxes:
            if int(box.cls[0]) == COW_CLASS_ID:
                detections.append({
                    "bbox": box.xyxy[0].tolist(),
                    "confidence": float(box.conf[0]),
                })

    num_det = len(detections)
    avg_conf = sum(d["confidence"] for d in detections) / num_det if num_det > 0 else 0.0

    if save:
        annotated = results[0].plot()
        out_path = output_dir / f"{image_path.stem}_detected.jpg"
        cv2.imwrite(str(out_path), annotated)

    return num_det, avg_conf, inference_ms


def run_image_detection(input_path: Path, model_name: str, conf: float, output_dir: Path, save: bool):
    """Detect cattle in one or more images."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Collect image paths
    if input_path.is_dir():
        images = sorted([f for f in input_path.iterdir() if f.suffix.lower() in IMAGE_EXTENSIONS])
        if not images:
            print(f"ERROR: No images found in {input_path}")
            return
        print(f"Found {len(images)} images in {input_path}")
    else:
        images = [input_path]

    print(f"Loading model: {model_name}")
    model = YOLO(model_name)
    print()

    total_detections = 0
    total_inference_ms = 0.0

    for img_path in images:
        num_det, avg_conf, inference_ms = detect_image(model, img_path, conf, output_dir, save)
        total_detections += num_det
        total_inference_ms += inference_ms

        status = f"{num_det} cattle" if num_det > 0 else "no cattle"
        conf_str = f"avg conf {avg_conf:.2f}" if num_det > 0 else ""
        print(f"  {img_path.name}: {status} {conf_str} ({inference_ms:.0f}ms)")

    avg_inference = total_inference_ms / len(images) if images else 0

    print()
    print("=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  Images processed:     {len(images)}")
    print(f"  Total detections:     {total_detections}")
    print(f"  Avg detections/image: {total_detections / len(images):.1f}")
    print(f"  Avg inference time:   {avg_inference:.1f}ms")
    if save:
        print(f"  Annotated images in:  {output_dir}/")


def run_video_detection(video_path: Path, model_name: str, conf: float, sample_rate: int, output_dir: Path, save_frames: bool):
    """Detect cattle in video frames."""
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading model: {model_name}")
    model = YOLO(model_name)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"ERROR: Cannot open video: {video_path}")
        return

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    print(f"Video: {video_path.name}")
    print(f"  Resolution: {width}x{height}")
    print(f"  FPS: {fps:.1f}")
    print(f"  Total frames: {total_frames}")
    print(f"  Duration: {total_frames / fps:.1f}s")
    print(f"  Processing 1 every {sample_rate} frames ({total_frames // sample_rate} frames to process)")
    print()

    csv_path = output_dir / f"{video_path.stem}_detections.csv"
    csv_file = open(csv_path, "w", newline="")
    csv_writer = csv.writer(csv_file)
    csv_writer.writerow(["frame_idx", "timestamp_s", "num_detections", "avg_confidence", "inference_ms"])

    frame_idx = 0
    processed = 0
    total_detections = 0
    total_inference_ms = 0
    max_detections_frame = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % sample_rate == 0:
            t0 = time.time()
            results = model(frame, conf=conf, verbose=False)
            inference_ms = (time.time() - t0) * 1000

            detections = []
            for r in results:
                for box in r.boxes:
                    if int(box.cls[0]) == COW_CLASS_ID:
                        detections.append({
                            "bbox": box.xyxy[0].tolist(),
                            "confidence": float(box.conf[0]),
                        })

            num_det = len(detections)
            avg_conf = sum(d["confidence"] for d in detections) / num_det if num_det > 0 else 0
            timestamp_s = frame_idx / fps

            csv_writer.writerow([frame_idx, f"{timestamp_s:.2f}", num_det, f"{avg_conf:.3f}", f"{inference_ms:.1f}"])

            total_detections += num_det
            total_inference_ms += inference_ms
            max_detections_frame = max(max_detections_frame, num_det)
            processed += 1

            if save_frames and num_det > 0:
                annotated = results[0].plot()
                frame_path = output_dir / f"frame_{frame_idx:06d}.jpg"
                cv2.imwrite(str(frame_path), annotated)

            if processed % 20 == 0:
                print(f"  Frame {frame_idx}/{total_frames} — {num_det} detections — {inference_ms:.0f}ms")

        frame_idx += 1

    cap.release()
    csv_file.close()

    avg_inference = total_inference_ms / processed if processed > 0 else 0
    avg_detections = total_detections / processed if processed > 0 else 0

    print()
    print("=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  Frames processed:       {processed}")
    print(f"  Total detections:       {total_detections}")
    print(f"  Avg detections/frame:   {avg_detections:.1f}")
    print(f"  Max detections (frame): {max_detections_frame}")
    print(f"  Avg inference time:     {avg_inference:.1f}ms ({1000/avg_inference:.1f} FPS)" if avg_inference > 0 else "")
    print(f"  CSV saved:              {csv_path}")
    print()
    print("NEXT STEPS:")
    print("  1. Review annotated frames in output/ (run with --save-frames)")
    print("  2. Compare detections vs manual count (ground truth)")
    print("  3. If recall >= 70% -> GO for POC 2 (tracking)")
    print("  4. If recall < 50% -> consider skipping to POC 3 (fine-tuning)")


if __name__ == "__main__":
    args = parse_args()

    # Support deprecated --video flag
    input_path = Path(args.input if args.input else args.video)

    if not input_path.exists():
        print(f"ERROR: Not found: {input_path}")
        exit(1)

    is_video = input_path.is_file() and input_path.suffix.lower() in VIDEO_EXTENSIONS
    is_image = input_path.is_file() and input_path.suffix.lower() in IMAGE_EXTENSIONS
    is_dir = input_path.is_dir()

    if is_video:
        run_video_detection(
            video_path=input_path,
            model_name=args.model,
            conf=args.conf,
            sample_rate=args.sample_rate,
            output_dir=Path(args.output_dir),
            save_frames=args.save_frames,
        )
    elif is_image or is_dir:
        run_image_detection(
            input_path=input_path,
            model_name=args.model,
            conf=args.conf,
            output_dir=Path(args.output_dir),
            save=True,  # always save for images
        )
    else:
        print(f"ERROR: Unsupported file type: {input_path.suffix}")
        print(f"  Supported images: {IMAGE_EXTENSIONS}")
        print(f"  Supported videos: {VIDEO_EXTENSIONS}")
        exit(1)
