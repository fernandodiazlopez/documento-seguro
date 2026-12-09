@echo off
rem Crea el programa en dist\Documento Seguro (usa el entorno .venv del proyecto).
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m pip install pyinstaller
".venv\Scripts\python.exe" empaquetado\crear_icono.py
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --name "Documento Seguro" --icon "%CD%\empaquetado\icono.ico" --add-data "%CD%\documento_seguro\ui\assets;documento_seguro\ui\assets" --exclude-module tkinter --exclude-module pytest --exclude-module numpy --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml --exclude-module PySide6.QtPdf --exclude-module PySide6.QtNetwork --exclude-module PySide6.QtWebEngineCore --workpath build --distpath dist --specpath build empaquetado\lanzador.py
rem OpenGL por software: un programa de ventanas normales no lo usa.
del /q "dist\Documento Seguro\_internal\PySide6\opengl32sw.dll" 2>nul
echo.
echo Listo: dist\Documento Seguro\Documento Seguro.exe
pause
