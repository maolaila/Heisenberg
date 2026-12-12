@echo off
cd /d D:\bxs495b\tools
if exist D:\work-jobs\bxs\logs\r56.log del D:\work-jobs\bxs\logs\r56.log
set GL_MODE=swiftshader
node render3.js D:\bxs495b\out\r56 19420 19920 R56 150 > D:\work-jobs\bxs\logs\r56.log 2>&1
echo DONE >> D:\work-jobs\bxs\logs\r56.log
