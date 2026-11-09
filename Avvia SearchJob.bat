@echo off
chcp 65001 >nul
title SearchJob
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows\avvia.ps1"
if errorlevel 1 pause
