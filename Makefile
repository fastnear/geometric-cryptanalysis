# Makefile — reproducible pipeline (PS3/Android), web demo, wasm build

PY := python3

.PHONY: all setup repro visuals ps3 android falsify test web wasm clean

all: repro visuals

setup:
	$(PY) -m pip install -U pip
	$(PY) -m pip install -r requirements.txt
	@echo "Setup done."

repro: ps3 android falsify

ps3:
	@echo "[PS3] running analysis…"
	$(PY) src/tools/analyze.py \
		--input detection_test_data/ps3_signatures.csv \
		--report detection_test_data/ps3_report.json \
		--out visualizations/comparison_ps3_nonce_reuse.png || true

android:
	@echo "[Android] running analysis…"
	$(PY) src/tools/analyze.py \
		--input detection_test_data/android_signatures.csv \
		--report detection_test_data/android_report.json \
		--out visualizations/comparison_random_baseline.png || true

visuals:
	@echo "[Viz] generating suite (PCA/t-SNE/cluster overlays)…"
	$(PY) src/tools/create_publication_figures.py || true

falsify:
	@echo "[Falsification] null vs. biased checks…"
	$(PY) examples/run_falsification_demo.py || true

test:
	pytest -q

web:
	@echo "[Web] bundles minimal demo under apps/web/"
	@mkdir -p apps/web
	cp -f visualizations/comparison_ps3_nonce_reuse.png apps/web/
	cp -f visualizations/comparison_random_baseline.png apps/web/
	cp -f visualizations/comparison_injected_clustering.png apps/web/ 2>/dev/null || true

wasm:
	@echo "[WASM] building sigviz_core and sig_geom_safety"
	cd crates/sigviz_core && wasm-pack build --target web --release
	cd crates/sig_geom_safety && wasm-pack build --target web --release

clean:
	@rm -rf target pkg node_modules __pycache__ .pytest_cache