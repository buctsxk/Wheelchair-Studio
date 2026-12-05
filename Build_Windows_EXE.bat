@echo off
setlocal
cd /d "%~dp0"
if not exist "src\chair.o3d" goto missing
if not exist "src\b65_palette_1.bmp" goto missing
call "src\Build_Windows_EXE.bat"
exit /b %errorlevel%
:missing
echo Required local wheelchair assets are missing. See ASSETS.md.
pause
exit /b 1
