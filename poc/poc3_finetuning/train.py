"""
POC 3 — Fine-tuning YOLOv8 para detecção aérea de gado

Treina YOLOv8m com dataset aéreo de bovinos e compara métricas
contra o baseline (COCO pré-treinado).

Uso:
    python train.py --data dataset/data.yaml
    python train.py --data dataset/data.yaml --model yolov8m.pt --epochs 100 --imgsz 1280
"""

import argparse
from pathlib import Path

from ultralytics import YOLO


def parse_args():
    parser = argparse.ArgumentParser(description="POC 3: Fine-tune YOLOv8 for aerial cattle detection")
    parser.add_argument("--data", type=str, required=True, help="Path to data.yaml")
    parser.add_argument("--model", type=str, default="yolov8m.pt", help="Base model for fine-tuning")
    parser.add_argument("--epochs", type=int, default=100, help="Training epochs")
    parser.add_argument("--imgsz", type=int, default=640, help="Image size (640 for speed, 1280 for accuracy)")
    parser.add_argument("--batch", type=int, default=8, help="Batch size (reduce if OOM)")
    parser.add_argument("--patience", type=int, default=20, help="Early stopping patience")
    parser.add_argument("--device", type=str, default=None, help="Device: cpu, 0 (GPU), mps (Apple Silicon)")
    parser.add_argument("--name", type=str, default="cattle_aerial", help="Run name")
    return parser.parse_args()


def main():
    args = parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        print(f"ERROR: data.yaml not found: {data_path}")
        print("Run download_dataset.py first")
        return

    # Auto-detect device
    device = args.device
    if device is None:
        import torch
        if torch.cuda.is_available():
            device = "0"
            print("Device: CUDA GPU")
        elif torch.backends.mps.is_available():
            device = "mps"
            print("Device: Apple Silicon (MPS)")
        else:
            device = "cpu"
            print("Device: CPU (will be slow)")

    print(f"Loading base model: {args.model}")
    model = YOLO(args.model)

    print()
    print("=" * 60)
    print("TRAINING CONFIG")
    print("=" * 60)
    print(f"  Base model:    {args.model}")
    print(f"  Dataset:       {args.data}")
    print(f"  Epochs:        {args.epochs}")
    print(f"  Image size:    {args.imgsz}")
    print(f"  Batch size:    {args.batch}")
    print(f"  Patience:      {args.patience}")
    print(f"  Device:        {device}")
    print()

    results = model.train(
        data=str(data_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        patience=args.patience,
        device=device,
        name=args.name,
        # Augmentation for aerial views
        augment=True,
        scale=0.5,       # simulate altitude variation
        fliplr=0.5,      # horizontal flip
        flipud=0.5,      # vertical flip (valid for top-down)
        mosaic=1.0,      # mosaic augmentation
        mixup=0.1,       # slight mixup
    )

    print()
    print("=" * 60)
    print("TRAINING COMPLETE")
    print("=" * 60)
    print(f"  Best model: runs/detect/{args.name}/weights/best.pt")
    print()
    print("NEXT: Evaluate with:")
    print(f"  python evaluate.py --model runs/detect/{args.name}/weights/best.pt --data {args.data}")
    print()
    print("Or test on your video:")
    print(f"  cd ../poc2_tracking")
    print(f"  .venv/bin/python track.py --video ../../data/videos/cattle.mp4 --model ../poc3_finetuning/runs/detect/{args.name}/weights/best.pt --ground-truth 14 --save-video")


if __name__ == "__main__":
    main()
