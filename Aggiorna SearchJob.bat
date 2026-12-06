@echo off
chcp 65001 >nul
title Aggiorna SearchJob
rem Tutto in un blocco: cmd lo legge prima di eseguirlo, cosi' la sostituzione di questo file non lo disturba.
(
  powershell -NoProfile -ExecutionPolicy Bypass -Command "& { . '%~dp0scripts\windows\aggiorna.ps1'; exit (Invoke-PersonalCopyScript -Root '%~dp0.') }"
  echo.
  if errorlevel 1 (echo Aggiornamento non eseguito: leggi il messaggio sopra.) else (echo Fatto. Riapri SearchJob con "Avvia SearchJob.bat": dipendenze e database si aggiornano da soli.)
  pause
  exit /b
)
