\
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $MyInvocation.MyCommand.Path)\..
if (!(Test-Path .venv)) { python -m venv .venv }
. .\.venv\Scripts\Activate.ps1
git fetch --all --prune
try { git pull --rebase origin main | Out-Null } catch { Write-Host "origin pull skipped: $_" }
try {
  git remote get-url upstream | Out-Null
  git fetch upstream | Out-Null
  git merge upstream/main | Out-Null
} catch { }
if (Test-Path requirements.txt) {
  pip install -r requirements.txt | Out-Null
}
Write-Host "✅ Updated. To run: .\.venv\Scripts\activate; python app.py"
