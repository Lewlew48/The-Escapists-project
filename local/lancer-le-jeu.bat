@echo off
setlocal
rem Lance The Escapists et la fenêtre annexe côte à côte, sans Docker ni Wine.
cd /d "%~dp0.."

rem « py » (lanceur Python pour Windows), sinon « python ».
set "PYTHON=py"
where py >nul 2>nul || set "PYTHON=python"

%PYTHON% "%~dp0launch.py"
if errorlevel 1 pause
