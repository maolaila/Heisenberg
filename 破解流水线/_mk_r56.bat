@echo off
set W=D:\bxs495b
set T=%W%\out\r56

if exist %T% rmdir /s /q %T%
mkdir %T%\app\assets\main
copy /y %W%\out\r50\app\assets\main\index.83574.js %T%\app\assets\main\index.83574.js >nul

cd /d %W%\tools
echo === gen_preload
node gen_preload.js --keys apkeys.json --container L6hQW --out %T%\preload.js
if errorlevel 1 echo GEN_FAIL

echo === apply_preload
node apply_preload.js --target %T%\app\assets\main\index.83574.js --keys apkeys.json --container L6hQW --gen %W%\tools\gen_preload.js --out %T%\app\assets\main\index.new.js
if errorlevel 1 echo APPLY_FAIL

if exist %T%\app\assets\main\index.new.js (
  move /y %T%\app\assets\main\index.new.js %T%\app\assets\main\index.83574.js >nul
  echo BUILD_OK
) else (
  echo BUILD_FAIL
)
