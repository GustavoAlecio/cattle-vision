PYTHON ?= python3

.PHONY: setup-poc1 setup-poc2 setup-poc3 poc1 poc2 poc3-download poc3-train poc3-eval clean

# --- Setup ---
setup-poc1:
	cd poc/poc1_detection && $(PYTHON) -m venv .venv && .venv/bin/pip install -r requirements.txt

setup-poc2:
	cd poc/poc2_tracking && $(PYTHON) -m venv .venv && .venv/bin/pip install -r requirements.txt

setup-poc3:
	cd poc/poc3_finetuning && $(PYTHON) -m venv .venv && .venv/bin/pip install -r requirements.txt

# --- POC 1: Detection ---
# Usage: make poc1 VIDEO=data/videos/sample.mp4
poc1:
	cd poc/poc1_detection && .venv/bin/python detect.py --input ../../$(VIDEO) --save-frames

# --- POC 2: Tracking ---
# Usage: make poc2 VIDEO=data/videos/sample.mp4 GT=14
poc2:
	cd poc/poc2_tracking && .venv/bin/python track.py --video ../../$(VIDEO) --ground-truth $(GT) --save-video

# --- POC 3: Fine-tuning ---
# Step 1: Download dataset (requires ROBOFLOW_API_KEY env var)
poc3-download:
	cd poc/poc3_finetuning && .venv/bin/python download_dataset.py

# Step 2: Train (auto-detects GPU/MPS/CPU)
# Usage: make poc3-train
poc3-train:
	cd poc/poc3_finetuning && .venv/bin/python train.py --data dataset/data.yaml

# Step 3: Evaluate on test image
# Usage: make poc3-eval IMAGE=data/images/teste.jpeg GT=7
poc3-eval:
	cd poc/poc3_finetuning && .venv/bin/python evaluate.py \
		--model runs/detect/cattle_aerial/weights/best.pt \
		--data dataset/data.yaml \
		--test-image ../../$(IMAGE) \
		--ground-truth $(GT)

# --- Clean ---
clean:
	rm -rf poc/poc1_detection/output poc/poc2_tracking/output poc/poc3_finetuning/output
	rm -rf poc/poc1_detection/.venv poc/poc2_tracking/.venv poc/poc3_finetuning/.venv
