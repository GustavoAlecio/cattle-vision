"""
POC 3 — Download de datasets aéreos de gado do Roboflow

Baixa o dataset "Aerial Cows" (Roboflow 100) em formato YOLOv8.
Requer API key do Roboflow (gratuita): https://app.roboflow.com/settings/api

Uso:
    export ROBOFLOW_API_KEY=your_key_here
    python download_dataset.py
    python download_dataset.py --dataset aerial-cows --version 1
"""

import argparse
import os
import sys
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(description="Download cattle aerial dataset from Roboflow")
    parser.add_argument("--output-dir", type=str, default="dataset", help="Directory to save dataset")
    parser.add_argument("--dataset", type=str, default="aerial-cows",
                        help="Roboflow dataset name (default: aerial-cows from Roboflow 100)")
    parser.add_argument("--workspace", type=str, default="roboflow-100",
                        help="Roboflow workspace (default: roboflow-100)")
    parser.add_argument("--version", type=int, default=1, help="Dataset version")
    parser.add_argument("--format", type=str, default="yolov8", help="Export format")
    return parser.parse_args()


def main():
    args = parse_args()

    api_key = os.environ.get("ROBOFLOW_API_KEY")
    if not api_key:
        print("ERROR: ROBOFLOW_API_KEY not set")
        print()
        print("Steps:")
        print("  1. Create free account at https://app.roboflow.com")
        print("  2. Go to Settings > API Key")
        print("  3. Run: export ROBOFLOW_API_KEY=your_key_here")
        print("  4. Re-run this script")
        sys.exit(1)

    from roboflow import Roboflow

    print(f"Connecting to Roboflow...")
    rf = Roboflow(api_key=api_key)

    print(f"Downloading: {args.workspace}/{args.dataset} v{args.version}")
    print(f"Format: {args.format}")
    print()

    project = rf.workspace(args.workspace).project(args.dataset)
    version = project.version(args.version)
    dataset = version.download(args.format, location=args.output_dir)

    print()
    print("=" * 60)
    print("DOWNLOAD COMPLETE")
    print("=" * 60)

    output = Path(args.output_dir)
    for split in ["train", "valid", "test"]:
        split_dir = output / split / "images"
        if split_dir.exists():
            count = len(list(split_dir.iterdir()))
            print(f"  {split}: {count} images")

    data_yaml = output / "data.yaml"
    if data_yaml.exists():
        print(f"  Config: {data_yaml}")

    print()
    print("NEXT: Run training with:")
    print(f"  python train.py --data {data_yaml}")


if __name__ == "__main__":
    main()
