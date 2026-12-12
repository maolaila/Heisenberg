@echo off
set W=D:\bxs495b
if exist %W%\out\r55 rmdir /s /q %W%\out\r55
mkdir %W%\out\r55\app\assets\main
copy /y %W%\out\r50\app\assets\main\index.83574.js %W%\out\r55\app\assets\main\index.83574.js >nul
cd /d D:\work-jobs\bxs\unpack
node fix_bridge4.js %W%\out\r55\app\assets\main\index.83574.js %W%\out\r55\app\assets\main\new.js
if exist %W%\out\r55\app\assets\main\new.js (
  move /y %W%\out\r55\app\assets\main\new.js %W%\out\r55\app\assets\main\index.83574.js >nul
  echo BUILD_OK
) else (
  echo BUILD_FAIL
)
