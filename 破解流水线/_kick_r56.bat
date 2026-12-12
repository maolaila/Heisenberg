@echo off
schtasks /delete /tn bxs_r56 /f >nul 2>&1
schtasks /create /tn bxs_r56 /tr "D:\work-jobs\bxs\_run_r56.bat" /sc once /st 00:00 /f >nul 2>&1
schtasks /run /tn bxs_r56
echo RUN
