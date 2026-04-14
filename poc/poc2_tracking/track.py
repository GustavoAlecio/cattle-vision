"""
POC 2 — Contagem com rastreamento ByteTrack

Pergunta: ByteTrack elimina dupla contagem corretamente em vídeo contínuo?

Uso:
    python track.py --video ../../data/videos/sample.mp4
    python track.py --video ../../data/videos/sample.mp4 --ground-truth 47 --save-video
"""

import argparse
import csv
import time
from pathlib import Path

import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO


COW_CLASS_ID = 19


def parse_args():
    parser = argparse.ArgumentParser(description="POC 2: Cattle counting with ByteTrack")
    parser.add_argument("--video", type=str, required=True, help="Path to input video")
    parser.add_argument("--model", type=str, default="yolov8m.pt", help="YOLO model to use")
    parser.add_argument("--conf", type=float, default=0.25, help="Confidence threshold")
    parser.add_argument("--sample-rate", type=int, default=3, help="Process 1 every N frames")
    parser.add_argument("--ground-truth", type=int, default=None, help="Real cattle count for comparison")
    parser.add_argument("--output-dir", type=str, default="output", help="Directory for results")
    parser.add_argument("--save-video", action="store_true", help="Save annotated video with tracking IDs")
    parser.add_argument("--lost-buffer", type=int, default=90, help="Frames to keep lost tracks alive")
    return parser.parse_args()


def run_tracking(video_path: str, model_name: str, conf: float, sample_rate: int,
                 ground_truth: int | None, output_dir: str, save_video: bool,
                 lost_buffer: int = 90):
    video_path = Path(video_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not video_path.exists():
        print(f"ERROR: Video not found: {video_path}")
        return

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

    print(f"Video: {video_path.name} ({width}x{height}, {fps:.1f}fps, {total_frames} frames)")
    print()

    # Tracker
    effective_fps = int(fps) // sample_rate
    tracker = sv.ByteTrack(
        track_activation_threshold=conf,
        lost_track_buffer=lost_buffer,
        minimum_matching_threshold=0.5,
        frame_rate=effective_fps,
    )
    print(f"Tracker: lost_buffer={lost_buffer}, match_threshold=0.5, effective_fps={effective_fps}")

    # Annotators
    box_annotator = sv.BoxAnnotator()
    label_annotator = sv.LabelAnnotator()

    # Video writer
    video_writer = None
    if save_video:
        out_path = output_dir / f"{video_path.stem}_tracked.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        video_writer = cv2.VideoWriter(str(out_path), fourcc, fps / sample_rate, (width, height))

    # CSV log
    csv_path = output_dir / f"{video_path.stem}_tracking.csv"
    csv_file = open(csv_path, "w", newline="")
    csv_writer = csv.writer(csv_file)
    csv_writer.writerow(["frame_idx", "timestamp_s", "active_tracks", "unique_ids_so_far"])

    all_tracker_ids = set()
    frame_idx = 0
    processed = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % sample_rate == 0:
            results = model(frame, conf=conf, verbose=False)

            # Filter cow detections
            r = results[0]
            mask = r.boxes.cls == COW_CLASS_ID
            if mask.any():
                filtered_boxes = r.boxes[mask]
                detections = sv.Detections(
                    xyxy=filtered_boxes.xyxy.cpu().numpy(),
                    confidence=filtered_boxes.conf.cpu().numpy(),
                    class_id=np.zeros(len(filtered_boxes), dtype=int),
                )
            else:
                detections = sv.Detections.empty()

            # Update tracker
            tracked = tracker.update_with_detections(detections)

            if tracked.tracker_id is not None:
                for tid in tracked.tracker_id:
                    all_tracker_ids.add(int(tid))

            active = len(tracked.tracker_id) if tracked.tracker_id is not None else 0
            timestamp_s = frame_idx / fps

            csv_writer.writerow([frame_idx, f"{timestamp_s:.2f}", active, len(all_tracker_ids)])

            # Annotate frame
            if save_video and video_writer is not None:
                labels = [f"#{tid}" for tid in tracked.tracker_id] if tracked.tracker_id is not None else []
                annotated = box_annotator.annotate(frame.copy(), tracked)
                annotated = label_annotator.annotate(annotated, tracked, labels)

                # Overlay count
                cv2.putText(annotated, f"Count: {len(all_tracker_ids)}", (20, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 3)
                video_writer.write(annotated)

            processed += 1
            if processed % 50 == 0:
                print(f"  Frame {frame_idx}/{total_frames} — active: {active}, unique: {len(all_tracker_ids)}")

        frame_idx += 1

    cap.release()
    csv_file.close()
    if video_writer is not None:
        video_writer.release()

    final_count = len(all_tracker_ids)

    print()
    print("=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  Frames processed:    {processed}")
    print(f"  Unique animals:      {final_count}")

    if ground_truth is not None:
        error = abs(final_count - ground_truth) / ground_truth * 100
        print(f"  Ground truth:        {ground_truth}")
        print(f"  Error:               {error:.1f}%")
        print()
        if error <= 20:
            print("  VERDICT: GO — Error ≤ 20%, tracking works")
        elif error <= 50:
            print("  VERDICT: PARTIAL — Error 20-50%, fine-tuning should improve")
        else:
            print("  VERDICT: NO-GO — Error > 50%, tracking unreliable with current detections")
    else:
        print()
        print("  TIP: Re-run with --ground-truth N to calculate error")

    print()
    print(f"  CSV saved: {csv_path}")
    if save_video:
        print(f"  Video saved: {output_dir / f'{video_path.stem}_tracked.mp4'}")


if __name__ == "__main__":
    args = parse_args()
    run_tracking(
        video_path=args.video,
        model_name=args.model,
        conf=args.conf,
        sample_rate=args.sample_rate,
        ground_truth=args.ground_truth,
        output_dir=args.output_dir,
        save_video=args.save_video,
        lost_buffer=args.lost_buffer,
    )
