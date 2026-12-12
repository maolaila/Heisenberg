@echo off
cd /d "D:\work-jobs\bxs\code"
schtasks /delete /tn bxs_observe /f >nul 2>&1
schtasks /create /tn bxs_observe /tr "cmd /c cd /d D:\work-jobs\bxs\code && python -u observe_task.py > D:\work-jobs\bxs\logs\observe.log 2>&1" /sc once /st 00:00 /f >nul 2>&1
schtasks /run /tn bxs_observe
echo TASK_RUN
timeout /t 3 >nul
tasklist | findstr python
