@echo off
chcp 65001 >nul
cd /d C:\Users\17604\qqbot\training
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set PY=C:\Users\17604\AppData\Local\Programs\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\python\python.exe
echo ==== %date% %time% 体检 ====>> audit.log
"%PY%" audit_replies.py --pairs 120 --rules >> audit.log 2>&1
echo ==== done ====>> audit.log
