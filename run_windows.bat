@echo off
echo === To-Do Flask Setup & Run ===
setlocal

if not exist venv (
    echo Creating virtual environment...
    py -m venv venv
)
call venv\Scripts\activate

echo Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt

set FLASK_APP=app.py
set FLASK_ENV=development
echo Starting server at http://127.0.0.1:5000
python app.py
