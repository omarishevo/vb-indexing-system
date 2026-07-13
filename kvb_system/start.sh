#!/usr/bin/env bash
# Quick start: creates venv, installs deps, builds dataset + trains model, runs app.
set -e
cd "$(dirname "$0")"

if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
source venv/bin/activate

pip install -r requirements.txt

echo ">> Building extended dataset from your Excel workbook..."
python scripts/extend_dataset.py

echo ">> Training FFNN..."
python scripts/train_model.py

echo ">> Starting Flask app on http://localhost:5000 ..."
python app.py
