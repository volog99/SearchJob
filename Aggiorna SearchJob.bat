@echo off
chcp 65001 >nul
title Aggiorna SearchJob
rem Tutto in un blocco: cmd lo legge prima di eseguirlo, cosi' la sostituzione di questo file non lo disturba.
(
  powershell -NoProfile -ExecutionPolicy Bypass -Command "& { . '%~dp0scripts\windows\aggiorna.ps1'; exit (Invoke-PersonalCopyScript -Root '%~dp0.') }"
  echo.
  rem codici di pulizia_sostituzione.py: 5 a meta', 4 nuova in uso senza la precedente salvata, 1-3 niente cambiato;
  rem oltre il 5 come 127 uv non trovato o 130 Ctrl+C lo script non e' arrivato alla sostituzione
  if errorlevel 6 (echo Aggiornamento non eseguito: leggi il messaggio sopra.) else if errorlevel 5 (echo Aggiornamento interrotto a meta': segui il messaggio sopra prima di riaprire SearchJob.) else if errorlevel 4 (echo Fatto, ma la versione di prima non e' stata salvata: si sistema al prossimo aggiornamento. Riapri SearchJob con "Avvia SearchJob.bat".) else if errorlevel 1 (echo Aggiornamento non eseguito: leggi il messaggio sopra.) else (echo Fatto. Riapri SearchJob con "Avvia SearchJob.bat": dipendenze e database si aggiornano da soli.)
  pause
  exit /b
)
