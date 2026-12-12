@echo off
schtasks /delete /tn bxs_r55 /f >nul 2>&1
schtasks /create /tn bxs_r55 /tr "D:\work-jobs\bxs\_run_r55.bat" /sc once /st 00:00 /f >nul 2>&1
schtasks /run /tn bxs_r55
echo RUN
