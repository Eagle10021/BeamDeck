; BeamDeck's Windows installer (Inno Setup 6). Built by build.py. Installs for the current user only, so no
; administrator rights are needed and yt-dlp can update itself.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F1D8C5E-2B7A-4E0B-9D53-BEA3DECC0001}
AppName=BeamDeck
AppVersion={#AppVersion}
AppPublisher=Eagle10021
AppPublisherURL=https://github.com/Eagle10021/BeamDeck
AppSupportURL=https://github.com/Eagle10021/BeamDeck/issues
DefaultDirName={localappdata}\Programs\BeamDeck
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=BeamDeck-Setup
SetupIconFile=beamdeck.ico
UninstallDisplayIcon={app}\BeamDeck.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no

[Tasks]
Name: "desktopicon"; Description: "Add a desktop shortcut"; Flags: unchecked
Name: "androidauto"; Description: "Android Auto: download Google's head unit and adb (needs an Android phone)"; Flags: unchecked

[InstallDelete]
; files of an older version that the new one no longer has
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\BeamDeck\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\BeamDeck"; Filename: "{app}\BeamDeck.exe"; Comment: "Videos, music and Android Auto in any BeamNG car"
Name: "{userdesktop}\BeamDeck"; Filename: "{app}\BeamDeck.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BeamDeckHelper.exe"; Parameters: "--install-mod"; StatusMsg: "Adding the BeamNG mod..."; Flags: runhidden
Filename: "{app}\BeamDeckHelper.exe"; Parameters: "--get-android-auto"; StatusMsg: "Downloading Android Auto's files from Google..."; Tasks: androidauto; Flags: runhidden
Filename: "{app}\BeamDeck.exe"; Description: "Open BeamDeck"; Flags: postinstall nowait skipifsilent
; an update started from BeamDeck's window runs silently and opens BeamDeck again
Filename: "{app}\BeamDeck.exe"; Flags: nowait; Check: Relaunch

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /T /IM BeamDeckHelper.exe"; Flags: runhidden; RunOnceId: "StopHelper"
Filename: "{app}\BeamDeckHelper.exe"; Parameters: "--remove-mod"; Flags: runhidden; RunOnceId: "RemoveMod"

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;

// A running helper holds files open. An earlier script install (install.ps1) has its own helper, which would
// keep answering on BeamDeck's port with the old version, so it is stopped too.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /T /IM BeamDeckHelper.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
       '-NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like ''python%''\" | ' +
       'Where-Object { $_.CommandLine -like ''*beamdeck-server.py*'' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"',
       '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
