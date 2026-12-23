@echo off
echo Starting BP Network Website...
where gunicorn >nul 2>&1
if %errorlevel%==0 (
    echo Using gunicorn...
    gunicorn -c gunicorn.conf.py "app:create_app()"
) else (
    echo Gunicorn not found, falling back to Flask dev server...
    python app.py
)
pause
