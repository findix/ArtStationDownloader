[Setup]
AppId=Findix.ArtStationDownloader
AppName=ArtStation Downloader
AppVersion=0.4.0
AppPublisher=findix
AppPublisherURL=https://github.com/findix/ArtStationDownloader
DefaultDirName={localappdata}\Programs\ArtStationDownloader
DefaultGroupName=ArtStation Downloader
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/ultra64
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=ArtStationDownloader-Windows-x64-Setup
SetupIconFile=..\assets\ArtStationDownloader.ico
UninstallDisplayIcon={app}\ArtStationDownloader.exe
WizardStyle=modern

[Files]
Source: "..\dist\ArtStationDownloader\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\ArtStation Downloader"; Filename: "{app}\ArtStationDownloader.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\ArtStationDownloader.exe"; Description: "Launch ArtStation Downloader"; Flags: postinstall nowait skipifsilent; WorkingDir: "{app}"
