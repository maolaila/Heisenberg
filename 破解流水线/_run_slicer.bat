@echo off
cd /d D:\work-jobs\bxs\unpack
if exist D:\work-jobs\bxs\logs\slice.log del D:\work-jobs\bxs\logs\slice.log
node slicer.js all > D:\work-jobs\bxs\logs\slice.log 2>&1
echo DONE
