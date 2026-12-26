#ifndef Bundle
  #error Pass /DBundle with the application directory
#endif
#ifndef ReleaseVersion
  #define ReleaseVersion "0.1.0"
#endif
[Setup]
AppId=TwistingSquares
AppName=Twisting Squares
AppVersion={#ReleaseVersion}
DefaultDirName={localappdata}\Programs\Twisting Squares
DefaultGroupName=Twisting Squares
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
OutputBaseFilename=Twisting-Squares-Windows-x64
Compression=lzma2
SolidCompression=yes

[Files]
Source: "{#Bundle}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Twisting Squares"; Filename: "{app}\Twisting Squares.exe"

[Run]
Filename: "{app}\Twisting Squares.exe"; Description: "Open Twisting Squares"; Flags: nowait postinstall skipifsilent
