# Build Wheelchair Studio Beta 1.0

This page is for maintainers, not ordinary players.

- Windows x64 with Python 3.12 or 3.13 x64, Tk and the Python launcher; internet access for the first dependency installation.
- Place the original matching `chair.o3d` and `b65_palette_1.bmp` in `src/` if you have the right to use them. The wheel-splitting code expects the project's matching geometry; an arbitrary model is not a drop-in replacement. See ASSETS.md.
- Double-click the root `Build_Windows_EXE.bat` (or `src/Build_Windows_EXE.bat`). The existing build script runs from `src/` and produces `src/dist/WheelchairStudio_Beta1_0_EN.exe` and `src/dist/WheelchairStudio_Beta1_0_CN.exe`.
- Confirm each executable works on a Windows PC without Python before distribution. Do not distribute binaries containing assets you are not authorized to redistribute.

## Tests

On Linux with Python, NumPy, Pillow, Tk, Lua 5.4 shared library and a display or Xvfb, run `python tests/run_tests.py` from the repository root (use `xvfb-run -a python tests/run_tests.py` on headless systems). The supplied test runner keeps the original tests' working directory in `src/` and adds `src/` and `tests/` to the import path. Some historical parser tests optionally use a previous build archive; none is included. Tests use synthetic fixtures and Lua mocks, not a live OpenOMSI session.
