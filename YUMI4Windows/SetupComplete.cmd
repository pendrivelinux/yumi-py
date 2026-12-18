@echo off
rem YUMI: runs once, as SYSTEM, when Windows setup finishes inside a Windows-On-VHD
rem image (only added when the image doesn't bring its own SetupComplete.cmd).
cd /d %SystemDrive%\
rem Setup leftovers
rd /s /q "%SystemDrive%\$WINDOWS.~BT" 2>nul
rd /s /q "%SystemDrive%\$WINDOWS.~LS" 2>nul
rd /s /q "%SystemDrive%\Users\defaultuser0" 2>nul
rem The local Admin account has no password; don't let it expire.
net accounts /maxpwage:unlimited >nul
rem Compress the Windows files, so the dynamic VHDX on the USB drive stays smaller.
compact /compactos:always >nul
del /q /f "%~f0"
