@echo off
schtasks /delete /tn bxs_slice /f >nul 2>&1
schtasks /create /tn bxs_slice /tr "D:\work-jobs\bxs\_run_slicer.bat" /sc once /st 00:00 /f >nul 2>&1
schtasks /run /tn bxs_slice
echo RUN
