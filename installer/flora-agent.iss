; Flora Agent for Windows — Inno Setup Installer
; Compile with Inno Setup 6+ (https://jrsoftware.org/isinfo.php)
; Usage: iscc.exe flora-agent.iss

#define MyAppName "Flora Agent"
#define MyAppShortName "FloraAgent"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "FraudSense Zambia"
#define MyAppURL "https://fraudsense.zm"
#define MyAppExeName "flora-agent-runner.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/support
AppUpdatesURL={#MyAppURL}/downloads
DefaultDirName={autopf}\{#MyAppShortName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=.\dist
OutputBaseFilename=FloraAgent-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
DisableProgramGroupPage=yes
CloseApplications=no
UninstallDisplayIcon={app}\flora.ico
UninstallDisplayName={#MyAppName} {#MyAppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Types]
Name: "full"; Description: "Full installation"
Name: "custom"; Description: "Custom installation"; Flags: iscustom

[Components]
Name: "agent"; Description: "Flora Agent core files"; Types: full custom; Flags: fixed
Name: "service"; Description: "Install as Windows Service (auto-start)"; Types: full
Name: "shortcuts"; Description: "Start Menu shortcuts"; Types: full

[Files]
; Agent runner core
Source: "src\flora-agent-runner.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "src\flora_agent\*"; DestDir: "{app}\flora_agent"; Flags: ignoreversion recursesubdirs createallsubdirs

; Embedded Python 3.12 (portable) — uncomment after downloading
; Source: "python-3.12.3-embed-amd64\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs

; Config templates
Source: "src\config.template.json"; DestDir: "{app}"; Flags: ignoreversion

; Service wrapper
Source: "src\service-wrapper.bat"; DestDir: "{app}"; Flags: ignoreversion

; Icon
Source: "src\flora.ico"; DestDir: "{app}"; Flags: ignoreversion

[Dir]
Name: "{app}\data"; Permissions: users-full
Name: "{app}\logs"; Permissions: users-full
Name: "{app}\config"; Permissions: users-full

[InstallDelete]
Type: filesandordirs; Name: "{app}\data\*"
Type: filesandordirs; Name: "{app}\logs\*"

[Registration]
; Register as a Windows Event Log source
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Services\EventLog\Application\{#MyAppShortName}"; ValueType: string; ValueName: "EventMessageFile"; ValueData: "{app}\python\python3.dll"; Flags: uninsdeletekey

[Run]
; Only run setup if user entered a token on the wizard page
Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"" --install --token=""{code:GetEnrollmentToken}"" --api=""{code:GetApiBaseUrl}"" --dir=""{app}"""; WorkingDir: "{app}"; Flags: runhidden; StatusMsg: "Registering agent with FraudSense Flora..."

[UninstallRun]
Filename: "{app}\python\python.exe"; Parameters: """{app}\flora-agent-runner.py"" --uninstall --dir=""{app}"""; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "FloraAgentUninstall"

[Icons]
Name: "{group}\{#MyAppName} Dashboard"; Filename: "https://fraudsense.zm/flora"; IconFilename: "{app}\flora.ico"
Name: "{group}\{#MyAppName} Service (restart)"; Filename: "net"; Parameters: "stop FloraAgent && net start FloraAgent"; WorkingDir: "{app}"; IconFilename: "{app}\flora.ico"
Name: "{group}\{#MyAppName} Logs"; Filename: "{app}\logs"; IconFilename: "{app}\flora.ico"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"; IconFilename: "{app}\flora.ico"
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\flora-agent-runner.py"; IconFilename: "{app}\flora.ico"

[CustomMessages]
EnrollmentTokenPageTitle=Enrollment Token
EnrollmentTokenPageDescription=Enter the Flora enrollment token from your FraudSense dashboard.
EnrollmentTokenLabel=&Enrollment token:
ApiBaseUrlLabel=&API base URL (optional):
InstallingLabel=Registering agent and configuring service...

[Code]
var
  EnrollmentTokenPage: TInputQueryWizardPage;
  ApiBaseUrl: String;

procedure InitializeWizard;
begin
  { Create custom wizard page for enrollment token }
  EnrollmentTokenPage := CreateInputQueryPage(
    wpSelectComponents,
    ExpandConstant('{cm:EnrollmentTokenPageTitle}'),
    ExpandConstant('{cm:EnrollmentTokenPageDescription}'),
    'You can find your enrollment token in the Flora dashboard under "Enrollment Studio".' + #13#10 +
    'Leave blank to configure manually after installation.'
  );

  { Enrollment token field }
  EnrollmentTokenPage.Add(
    ExpandConstant('{cm:EnrollmentTokenLabel}'),
    False
  );

  { API base URL field (optional) }
  EnrollmentTokenPage.Add(
    ExpandConstant('{cm:ApiBaseUrlLabel}'),
    False
  );

  { Set default values }
  EnrollmentTokenPage.Values[0] := '';
  EnrollmentTokenPage.Values[1] := 'http://localhost:8001/api/v1';
end;

function GetEnrollmentToken(Param: String): String;
begin
  Result := EnrollmentTokenPage.Values[0];
end;

function GetApiBaseUrl(Param: String): String;
begin
  if EnrollmentTokenPage.Values[1] = '' then
    Result := 'http://localhost:8001/api/v1'
  else
    Result := EnrollmentTokenPage.Values[1];
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    { Create data directory if it doesn't exist }
    if not DirExists(ExpandConstant('{app}\data')) then
      CreateDir(ExpandConstant('{app}\data'));
    if not DirExists(ExpandConstant('{app}\logs')) then
      CreateDir(ExpandConstant('{app}\logs'));
    if not DirExists(ExpandConstant('{app}\config')) then
      CreateDir(ExpandConstant('{app}\config'));

    { Save enrollment config }
    if EnrollmentTokenPage.Values[0] <> '' then
    begin
      SaveStringToFile(
        ExpandConstant('{app}\config\install.conf'),
        'ENROLLMENT_TOKEN=' + EnrollmentTokenPage.Values[0] + #13#10 +
        'API_BASE_URL=' + GetApiBaseUrl('') + #13#10,
        False
      );
    end;
  end;
end;
