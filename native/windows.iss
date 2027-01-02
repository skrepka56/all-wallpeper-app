#ifndef Edition
  #error "Pass /DEdition=Python or /DEdition=Rust"
#endif
#define Product "All Wallpaper " + Edition + " Edition"
#define Base "All-Wallpaper-" + Edition + "-Windows-x64"
; Keep the installed filename stable for existing shortcuts and upgrades.
#define Program "All-Wallpeper-" + Edition + ".exe"
[Setup]
AppId=AllWallpeper.{#Edition}
AppName={#Product}
AppVersion={#Version}
VersionInfoVersion={#Version}.0
AppPublisher=All Wallpaper Project
DefaultDirName={localappdata}\Programs\All Wallpaper {#Edition}
DefaultGroupName={#Product}
UninstallDisplayIcon={app}\{#Program}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=no
WizardStyle=modern
SetupIconFile=desktop\icon.ico
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename={#Base}-Setup
Compression=lzma2/fast
SolidCompression=yes
ChangesAssociations=no
CloseApplications=yes
RestartApplications=no
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "..\dist\{#Base}-Portable.exe"; DestDir: "{app}"; DestName: "{#Program}"; Flags: ignoreversion
Source: "installed.marker"; DestDir: "{app}"; DestName: "All-Wallpaper-{#Edition}.installed"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY.md"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\{#Product}"; Filename: "{app}\{#Program}"
Name: "{userdesktop}\{#Product}"; Filename: "{app}\{#Program}"; Tasks: desktopicon
[Run]
Filename: "{app}\{#Program}"; Description: "Launch {#Product}"; Flags: nowait postinstall skipifsilent
