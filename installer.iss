; Inno Setup script for Pointer Buddy - build_windows.bat runs this for you.
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{8F3A2C1E-6B7D-4E2A-9C1F-5D4B3A2E1F00}
AppName=Pointer Buddy
AppVersion={#MyAppVersion}
AppPublisher=Pointer Buddy
AppPublisherURL=https://github.com/ItsTochi-sys/pointer-buddy
DefaultDirName={autopf}\Pointer Buddy
DefaultGroupName=Pointer Buddy
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=PointerBuddySetup-{#MyAppVersion}
SetupIconFile=buddy.ico
UninstallDisplayIcon={app}\Pointer Buddy.exe
UninstallDisplayName=Pointer Buddy
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Put Buddy on my desktop"
Name: "startup"; Description: "Start Buddy when Windows starts"; Flags: unchecked

[Files]
Source: "dist\Pointer Buddy\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Pointer Buddy"; Filename: "{app}\Pointer Buddy.exe"
Name: "{autodesktop}\Pointer Buddy"; Filename: "{app}\Pointer Buddy.exe"; Tasks: desktopicon
Name: "{userstartup}\Pointer Buddy"; Filename: "{app}\Pointer Buddy.exe"; Tasks: startup

[Run]
Filename: "{app}\Pointer Buddy.exe"; Description: "Start Buddy now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM ""Pointer Buddy.exe"" /F"; Flags: runhidden; RunOnceId: "StopBuddy"
