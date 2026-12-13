@echo off
rem Lance The Escapists et la fenêtre annexe côte à côte, sans Docker ni Wine.
py "%~dp0launch.py"
if errorlevel 1 pause
