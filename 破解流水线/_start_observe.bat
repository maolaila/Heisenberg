@echo off
cd /d D:\work-jobs\bxs\code\破解流水线
if not exist D:\work-jobs\bxs\logs mkdir D:\work-jobs\bxs\logs
start "" /b python -u observe_task.py > D:\work-jobs\bxs\logs\observe.log 2>&1
echo STARTED
