@echo off
echo === stopping llama-server
taskkill /im llama-server.exe /f 2>nul
taskkill /im llama-server-x64.exe /f 2>nul
echo === stopping any model python
taskkill /im python.exe /f 2>nul
echo === done
tasklist | findstr /i /C:"llama" /C:"python"
