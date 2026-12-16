param([string]$Browser = 'chrome')
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$py = Join-Path $repo 'venv/Scripts/python.exe'
$smokeDir = Join-Path ([System.IO.Path]::GetTempPath()) ('silicon-smoke-' + [guid]::NewGuid())
New-Item -Type Directory $smokeDir | Out-Null
$env:SILICON_SMOKE_DB = Join-Path $smokeDir 'smoke.sqlite3'
$env:PYTHONPATH = $smokeDir
$env:SMOKE_BROWSER = $Browser
$env:NEXT_TELEMETRY_DISABLED = '1'
@"
import os
from silicon_registry.test_settings import *
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': os.environ['SILICON_SMOKE_DB']}}
ALLOWED_HOSTS = ['localhost', '127.0.0.1']
CSRF_TRUSTED_ORIGINS = ['http://127.0.0.1:3000']
"@ | Set-Content -LiteralPath (Join-Path $smokeDir 'silicon_smoke_settings.py')
$manage = Join-Path $repo 'backend/manage.py'
foreach ($port in 3000,8000) {
  if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $port already has a listener. Stop it before running the disposable smoke test."
  }
}
& $py $manage migrate --settings=silicon_smoke_settings --noinput --verbosity 0
if ($LASTEXITCODE -ne 0) { throw 'Disposable migration failed.' }
& $py $manage shell --settings=silicon_smoke_settings -c "from registry.models import Component,Distro,User,Machine; User.objects.create_user('contributor', password='smoke-only-pass-95'); User.objects.create_user('reviewer', role_type='MAINTAINER', password='smoke-only-pass-95'); Machine.objects.create(vendor='Smoke Test',series='Laptop',model_name='T14'); Component.objects.create(name='Smoke adapter',type='WIFI'); Distro.objects.create(name='Smoke Linux',version='1')"
if ($LASTEXITCODE -ne 0) { throw 'Fixture creation failed.' }
$back = $null
$front = $null
try {
  $back = Start-Process -FilePath $py -ArgumentList 'manage.py','runserver','127.0.0.1:8000','--settings=silicon_smoke_settings','--noreload' -WorkingDirectory (Join-Path $repo 'backend') -WindowStyle Hidden -PassThru
  $front = Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList 'node_modules/next/dist/bin/next','start','--hostname','127.0.0.1' -WorkingDirectory (Join-Path $repo 'frontend') -WindowStyle Hidden -PassThru
  foreach ($url in 'http://127.0.0.1:8000/health/ready/','http://127.0.0.1:3000/login') {
    for ($attempt=0; $attempt -lt 20; $attempt++) {
      try { Invoke-WebRequest -Uri $url -TimeoutSec 2 | Out-Null; break }
      catch { if ($attempt -eq 19) { throw }; Start-Sleep -Milliseconds 250 }
    }
  }
  & node (Join-Path $repo 'frontend/tests/browser-smoke.mjs')
  if ($LASTEXITCODE -ne 0) { throw 'Browser workflow failed.' }
} finally {
  foreach ($process in $front,$back) {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id }
  }
}
