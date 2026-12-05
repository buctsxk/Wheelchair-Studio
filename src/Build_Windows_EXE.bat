@echo off
setlocal
cd /d "%~dp0"
set "ENV=.build_beta10"
set "PY=%~dp0%ENV%\Scripts\python.exe"
if exist "%PY%" (
 "%PY%" -c "import sys,struct,tkinter; assert (3,10)<=sys.version_info[:2]<=(3,14) and struct.calcsize('P')==8" >nul 2>&1
 if not errorlevel 1 goto deps
 rmdir /s /q "%ENV%"
)
for %%V in (3.13 3.12 3.11 3.10 3.14) do (
 py -%%V -c "import struct,tkinter; assert struct.calcsize('P')==8" >nul 2>&1
 if not errorlevel 1 (
  py -%%V -m venv "%ENV%"
  if not errorlevel 1 goto deps
 )
)
python -c "import sys,struct,tkinter; assert (3,10)<=sys.version_info[:2]<=(3,14) and struct.calcsize('P')==8" >nul 2>&1
if errorlevel 1 goto badpython
python -m venv "%ENV%"
if errorlevel 1 goto fail
:deps
"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto fail
"%PY%" -m pip install --only-binary=:all: -r requirements.txt pyinstaller
if errorlevel 1 goto fail
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name WheelchairStudio_Beta1_0_EN --hidden-import beta_locale --hidden-import beta_keys --hidden-import prepare --hidden-import universal --hidden-import vehicle_editor --hidden-import vehicle_render --hidden-import device_geometry --hidden-import cabin_floor --hidden-import r9_mesh --hidden-import r9_install --hidden-import r9_studio --add-data "NOTICE.txt;." --add-data "chair.o3d;." --add-data "b65_palette_1.bmp;." --add-data "white.png;." --add-data "mesh_template.cfg;." --add-data "core.lua;." prepare.py
if errorlevel 1 goto fail
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name WheelchairStudio_Beta1_0_CN --hidden-import beta_locale --hidden-import beta_keys --hidden-import prepare --hidden-import universal --hidden-import vehicle_editor --hidden-import vehicle_render --hidden-import device_geometry --hidden-import cabin_floor --hidden-import r9_mesh --hidden-import r9_install --hidden-import r9_studio --add-data "NOTICE.txt;." --add-data "chair.o3d;." --add-data "b65_palette_1.bmp;." --add-data "white.png;." --add-data "mesh_template.cfg;." --add-data "core.lua;." WheelchairStudio_CN.py
if errorlevel 1 goto fail
if not exist "dist\WheelchairStudio_Beta1_0_EN.exe" goto fail
if not exist "dist\WheelchairStudio_Beta1_0_CN.exe" goto fail
echo Built English and Chinese Beta 1.0 EXEs in dist.
pause
exit /b 0
:badpython
echo Install Python 3.12 or 3.13 x64 with launcher and Tk from python.org on the BUILD PC only.
:fail
echo Build failed. See errors above.
pause
exit /b 1
