@echo off
chcp 65001 >nul
cd /d C:\Users\17604\qqbot\memes-live
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set PY=C:\Users\17604\AppData\Local\Programs\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\python\python.exe

echo ==== %date% %time% 榜单 ====>> refresh.log
"%PY%" refresh.py --signals-only >> refresh.log 2>&1

echo ==== %date% %time% 群聊新词 ====>> refresh.log
"%PY%" collect_chat_terms.py --days 7 >> refresh.log 2>&1

echo ==== done ====>> refresh.log
