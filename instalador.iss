; Compilar: ISCC /DVersao=1.0.0 instalador.iss  (usa dist\ficha.exe)
#ifndef Versao
  #error Informe a versao com /DVersao=x.y.z
#endif
#ifndef Nome
  #define Nome "Ficha de Ponto"
#endif
#ifndef Id
  #define Id "WinnerGames.FichaPonto"
#endif

[Setup]
AppId={#Id}
AppName={#Nome}
AppVersion={#Versao}
AppPublisher=Winner Games
; Por usuário: não pede administrador e a pasta aceita gravar o banco e o config.json
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#Nome}
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=dist
OutputBaseFilename=FichaPonto-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
UninstallDisplayName={#Nome}

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

; ficha_ponto.db e config.json são criados pelo programa: nunca entram aqui, para a
; atualização não sobrescrever nem a desinstalação apagar
[Files]
Source: "dist\ficha.exe"; DestDir: "{app}"; Flags: ignoreversion

; Os PDFs são gravados na pasta de trabalho do atalho
[Dirs]
Name: "{userdocs}\{#Nome}"; Flags: uninsneveruninstall

[Icons]
Name: "{userprograms}\{#Nome}"; Filename: "{app}\ficha.exe"; WorkingDir: "{userdocs}\{#Nome}"
Name: "{userdesktop}\{#Nome}"; Filename: "{app}\ficha.exe"; WorkingDir: "{userdocs}\{#Nome}"

[Run]
Filename: "{app}\ficha.exe"; WorkingDir: "{userdocs}\{#Nome}"; Description: "Abrir a {#Nome}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\ficha.exe"; WorkingDir: "{userdocs}\{#Nome}"; Flags: nowait skipifnotsilent

[UninstallDelete]
Type: files; Name: "{app}\atualizacao.txt"

[Code]
function EmUso(Caminho: String): Boolean;
var
  Arquivo: TFileStream;
begin
  Result := False;
  if FileExists(Caminho) then
  try
    Arquivo := TFileStream.Create(Caminho, fmOpenReadWrite or fmShareExclusive);
    Arquivo.Free;
  except
    Result := True;
  end;
end;

// Na atualização automática o programa ainda está fechando: espera até 30 segundos
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  I: Integer;
begin
  Result := '';
  for I := 1 to 60 do
  begin
    if not EmUso(ExpandConstant('{app}\ficha.exe')) then
      exit;
    Sleep(500);
  end;
  Result := 'O programa está aberto. Feche todas as janelas dele e tente de novo.';
end;
