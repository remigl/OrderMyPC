$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$setup = Join-Path $PSScriptRoot 'dist\SmartSorter-Setup.exe'
if (-not (Test-Path -LiteralPath $setup)) {
    python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installation des dépendances impossible' }
    python -m unittest -v
    if ($LASTEXITCODE -ne 0) { throw 'Tests en échec' }
    python build.py
    if ($LASTEXITCODE -ne 0) { throw 'Compilation en échec' }
}
$result = Start-Process -FilePath $setup -PassThru -Wait
if ($result.ExitCode -ne 0) { throw 'Installation interrompue' }
