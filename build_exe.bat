@echo off
echo Building Albert The Wrench PDF Reader...

:: Navigate to the project directory
cd /d "C:\Users\lgrhd\Desktop\Albert-s-PDF-Viewer"

:: Check if requirements are installed
pip install -r requirements.txt

:: Check if icon exists
if not exist "icon.ico" (
    echo Warning: icon.ico not found in the directory!
    echo Building without custom icon...
    pyinstaller --onefile --windowed --name "Albert The Wrench PDF Reader" --add-data "icon.ico;." pdf_reader.py
) else (
    echo Building with custom icon...
    pyinstaller --onefile --windowed --name "Albert The Wrench PDF Reader" --icon=icon.ico --add-data "icon.ico;." pdf_reader.py
)

echo Build completed!

:: Clean up build files
echo Cleaning up build files...
if exist "build" rmdir /s /q "build"
if exist "Albert The Wrench PDF Reader.spec" del "Albert The Wrench PDF Reader.spec"

echo.
echo Done! Your EXE file is in the 'dist' folder.
echo You can now run "Albert The Wrench PDF Reader.exe"
pause