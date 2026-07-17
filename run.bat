@echo off
echo Installing dependencies...
pip install -r requirements.txt
echo.
echo Starting Sound Generator...
echo Open http://localhost:5000 in your browser
echo.
python server.py
pause
