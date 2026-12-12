@echo off
cd /d "D:\work-jobs\bxs\code"
start "observe" /min cmd /c python -u "D:\work-jobs\bxs\code\observe_task.py" > "D:\work-jobs\bxs\logs\observe.log" 2>&1
echo STARTED
timeout /t 2 >nul
tasklist | findstr /C:"python.exe"
