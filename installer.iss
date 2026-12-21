; Inno Setup 6 script for dist\Premo-Setup.exe.
; build.py compiles it after building dist\Premo\, passing /DAppVersion.
; Installs for the current user only (no admin prompt) into %LOCALAPPDATA%\Programs.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Premo"
#define AppExe "Premo.exe"
#define RepoURL "https://github.com/kitsorfan/Premo"
; The app was called Video Space Saver up to 1.8.0. The same AppId updates those copies, in their folder.
#define OldAppName "Video Space Saver"
#define OldAppExe "VideoSpaceSaver.exe"

[Setup]
AppId={{8F2A6C1E-3B5D-4E7A-9C2F-1D4B6A8E0F35}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Kitsos Orfanopoulos
AppPublisherURL=https://www.kitsorfan.com
AppSupportURL={#RepoURL}/issues
AppUpdatesURL={#RepoURL}/releases
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} installer
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=Premo-Setup
SetupIconFile=build\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "sendto"; Description: "Add ""{#AppName}"" to the right-click Send to menu"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\Premo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Clear out files from an older version before copying the new ones.
Type: filesandordirs; Name: "{app}\_internal"
; Video Space Saver's program and shortcuts, which Premo's replace.
Type: files; Name: "{app}\{#OldAppExe}"
Type: files; Name: "{autoprograms}\{#OldAppName}.lnk"
Type: files; Name: "{autodesktop}\{#OldAppName}.lnk"
Type: files; Name: "{usersendto}\{#OldAppName}.lnk"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{usersendto}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: sendto

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; An update the app started itself (update_install.py) runs silently with /RELAUNCH=1: open the app again.
Filename: "{app}\{#AppExe}"; Flags: nowait runasoriginaluser; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;
