@echo off
schtasks /delete /tn bxs_v50 /f >nul 2>&1
schtasks /create /tn bxs_v50 /tr "D:\work-jobs\bxs\_verify50.bat" /sc once /st 00:00 /f >nul 2>&1
schtasks /run /tn bxs_v50
echo RUN
