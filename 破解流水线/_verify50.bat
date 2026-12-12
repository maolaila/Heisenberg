@echo off
cd /d D:\work-jobs\bxs\tools
if exist D:\work-jobs\bxs\logs\verify.log del D:\work-jobs\bxs\logs\verify.log
set GL_MODE=swiftshader
node render3.js D:\bxs495b\out\r50 19400 19900 V50 90 > D:\work-jobs\bxs\logs\verify.log 2>&1
echo DONE
