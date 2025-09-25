#!/usr/bin/env bash
set -e
echo "=== To-Do Flask Setup & Run ==="
if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
export FLASK_APP=app.py
export FLASK_ENV=development
echo "Starting server at http://127.0.0.1:5000"
python app.py
