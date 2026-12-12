#ifndef AppSource
  #error AppSource is required
#endif
#ifndef AppVersion
  #error AppVersion is required
#endif
#ifndef OutputDirectory
  #error OutputDirectory is required
#endif
#ifndef SetupName
  #error SetupName is required
#endif

[Setup]
AppId=HornUndHorn.PlanCheck
AppName=PlanCheck
AppVersion={#AppVersion}
AppPublisher=Horn und Horn Ingenieure
DefaultDirName={localappdata}\Programs\PlanCheck
DefaultGroupName=PlanCheck
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDirectory}
OutputBaseFilename={#SetupName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\PlanCheck.exe

[Files]
Source: "{#AppSource}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\PlanCheck"; Filename: "{app}\PlanCheck.exe"; WorkingDir: "{app}"
