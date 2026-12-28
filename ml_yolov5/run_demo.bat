@echo off
chcp 65001 >nul
rem ============================================================
rem One-click launcher for ml_yolov5 demo (Windows batch)
rem What it does:
rem   1) switch console to UTF-8 so Chinese output displays correctly
rem   2) cd to the project root (parent of this ml_yolov5 folder)
rem   3) run demo_predict.py with the project's virtual env python
rem      (.venv\Scripts\python.exe) -- NEVER the system python,
rem      otherwise YOLOv5 would try to pip install missing deps
rem   4) forward all extra args (%*) to demo_predict.py
rem   5) pause so the window stays open after finishing
rem Double-click this file, or run: ml_yolov5\run_demo.bat [args...]
rem ============================================================
rem 1) UTF-8 console
chcp 65001 >nul
rem 2) project root = parent directory of this script (%~dp0 = ml_yolov5\)
cd /d "%~dp0.."
rem 3) run demo with venv python; output images go to ml_yolov5\demo\
".venv\Scripts\python.exe" "ml_yolov5\demo_predict.py" %*
echo.
rem 4) keep window open (useful when double-clicked)
pause
