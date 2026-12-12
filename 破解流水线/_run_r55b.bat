@echo off
cd /d D:\bxs495b\tools
if exist D:\work-jobs\bxs\logs\r55.log del D:\work-jobs\bxs\logs\r55.log
set GL_MODE=swiftshader
node render3.js D:\bxs495b\out\r55 19410 19910 R55 150 > D:\work-jobs\bxs\logs\r55.log 2>&1
echo DONE >> D:\work-jobs\bxs\logs\r55.log
