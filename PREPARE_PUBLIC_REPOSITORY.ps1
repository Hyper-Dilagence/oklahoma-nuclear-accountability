# User-controlled deployment. No credentials are stored in project files.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Run-Step([scriptblock]$Command) { & $Command; if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE). No further steps executed." } }
foreach ($tool in @('git','gh','py')) { if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Install $tool first. See README.md." } }
if (Test-Path '.git') { throw 'This directory already has a Git repository. Use a freshly extracted deployment folder to avoid modifying an existing repo.' }
Run-Step { py -3 -m unittest test_update_feed test_public_data test_deploy test_launch }
Run-Step { py -3 deployment_check.py }
Write-Host 'Review site/index.html and the published metadata before creating a PUBLIC repository.'
Write-Host 'The complete research archive, raw snapshots and credentials are not included in this deployment package.'
$repo = Read-Host 'New repository name (for example oklahoma-nuclear-accountability)'
if ($repo -notmatch '^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$') { throw 'Use a simple repository name, without an owner or URL.' }
if ((Read-Host "Type PUBLISH to approve creating PUBLIC repository '$repo'") -cne 'PUBLISH') { Write-Host 'Canceled. Nothing published.'; exit 0 }
& gh auth status
if ($LASTEXITCODE -ne 0) { Run-Step { gh auth login --hostname github.com --web --git-protocol https } }
Run-Step { gh auth setup-git }
Run-Step { git init -b main }
# Stage only reviewed deployment files, not everything in the directory.
Run-Step { git add -- .gitignore .github/workflows/update.yml site/index.html site/updates.json site/social-preview.png launch_config.py test_launch.py .github/ISSUE_TEMPLATE/correction.md sources.json verified_payload_hashes.json public_data.py update_feed.py serve.py deployment_check.py test_deploy.py test_update_feed.py test_public_data.py README.md PREPARE_PUBLIC_REPOSITORY.ps1 START_LIVE_ATLAS.bat START_OFFLINE_ATLAS.bat }
Run-Step { git commit -m 'Initial public accountability atlas deployment' }
Run-Step { gh repo create $repo --public --source . --remote origin --push }
Write-Host 'Repository created. Open its Settings > Pages and choose GitHub Actions as Source.'
Write-Host 'Confirm public Issues are enabled (Settings > General > Features) to activate the correction link.'
Write-Host 'Add the optional SEC_CONTACT repository secret, then run Refresh and publish public atlas in Actions.'
Run-Step { gh repo view --web }
