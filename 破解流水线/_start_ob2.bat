@echo off
schtasks /delete /tn bxs_observe2 /f >nul 2>&1
schtasks /create /tn bxs_observe2 /tr "cmd /c cd /d D:\work-jobs\bxs\code && python -u observe_task.py > D:\work-jobs\bxs\logs\observe2.log 2>&1" /sc once /st 00:00 /f >nul 2>&1
schtasks /run /tn bxs_observe2
echo RUNNING
