@echo off
echo Starting BP Network Website in development mode...
set FLASK_ENV=development
set FLASK_DEBUG=1
python app.py
pause
