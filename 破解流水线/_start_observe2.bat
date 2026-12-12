@echo off
cd /d "D:\work-jobs\bxs\code"
start "" /b python -u "D:\work-jobs\bxs\code\observe_task.py" > "D:\work-jobs\bxs\logs\observe.log" 2>&1
echo STARTED
