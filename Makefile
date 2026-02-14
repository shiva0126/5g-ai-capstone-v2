PYTHON ?= python3
UVICORN ?= uvicorn
HOST ?= 0.0.0.0
API1_PORT ?= 8001
API2_PORT ?= 8002
API1_APP ?= src.api.main:app
API2_APP ?= src.api2.main:app

.PHONY: install check run-api1 run-api2 run-both
.PHONY: build-master train-zoo retrain
.PHONY: iterate-train
.PHONY: export-report
.PHONY: train-log

install:
	$(PYTHON) -m pip install -r requirements.txt

check:
	$(PYTHON) -m compileall src/api2

build-master:
	$(PYTHON) src/pipeline/dataset_builder.py --external-dir data/external --out data/raw/master_dataset.parquet

train-zoo:
	$(PYTHON) src/training/train_model_zoo.py --data data/raw/master_dataset.parquet --out-dir models/zoo --max-labeled 120000 --seed 42

retrain: build-master train-zoo

iterate-train:
	$(PYTHON) scripts/iterate_training.py

export-report:
	$(PYTHON) scripts/export_training_report.py

train-log:
	$(PYTHON) scripts/train_and_log.py

run-api1:
	$(UVICORN) $(API1_APP) --host $(HOST) --port $(API1_PORT)

run-api2:
	$(UVICORN) $(API2_APP) --host $(HOST) --port $(API2_PORT)

run-both:
	API1_BASE_URL=http://127.0.0.1:$(API1_PORT) $(UVICORN) $(API1_APP) --host $(HOST) --port $(API1_PORT) & \
	API1_BASE_URL=http://127.0.0.1:$(API1_PORT) $(UVICORN) $(API2_APP) --host $(HOST) --port $(API2_PORT) & \
	wait
