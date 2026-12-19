@echo off
setlocal
pushd "%~dp0" || exit /b 1
python -m PyInstaller --noconfirm packaging\desktop.spec || goto failed
set QT_QPA_PLATFORM=offscreen
start "" /wait "dist\ArtStationDownloader\ArtStationDownloader.exe" --self-test
if errorlevel 1 goto failed
set QT_QPA_PLATFORM=
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; Compress-Archive -Path dist\ArtStationDownloader -DestinationPath dist\ArtStationDownloader-Windows-x64.zip -CompressionLevel Optimal -Force" || goto failed
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=ISCC.exe"
"%ISCC%" /Qp packaging\windows.iss || goto failed
popd
exit /b 0
:failed
popd
exit /b 1
