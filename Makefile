PYTHON ?= python3

.PHONY: setup-poc1 setup-poc2 poc1 poc2 clean

# --- Setup ---
setup-poc1:
	cd poc/poc1_detection && $(PYTHON) -m venv .venv && .venv/bin/pip install -r requirements.txt

setup-poc2:
	cd poc/poc2_tracking && $(PYTHON) -m venv .venv && .venv/bin/pip install -r requirements.txt

# --- Run POCs ---
# Usage: make poc1 VIDEO=data/videos/sample.mp4
poc1:
	cd poc/poc1_detection && .venv/bin/python detect.py --video ../../$(VIDEO) --save-frames

# Usage: make poc2 VIDEO=data/videos/sample.mp4 GT=47
poc2:
	cd poc/poc2_tracking && .venv/bin/python track.py --video ../../$(VIDEO) --ground-truth $(GT) --save-video

# --- Clean ---
clean:
	rm -rf poc/poc1_detection/output poc/poc2_tracking/output
	rm -rf poc/poc1_detection/.venv poc/poc2_tracking/.venv
