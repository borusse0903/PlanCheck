@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -m plancheck.native_check
if errorlevel 1 (echo Rueckfallbetrieb oder Fehler. Bitte Ausgabe sichern.) else (echo Beide Prozesse und alle acht Funktionen erfolgreich getestet.)
pause
