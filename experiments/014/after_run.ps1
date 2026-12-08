$ErrorActionPreference='Stop'
Set-Location C:\SceneGraph
$waitId=[int](Get-Content experiments/014/queue_v2.pid)
if (Get-Process -Id $waitId -ErrorAction SilentlyContinue) { Wait-Process -Id $waitId }
if (-not (Select-String -Quiet -Path experiments/014/queue_v2.stdout.log -Pattern '^PAIR_RUN_FINISHED$')) { throw 'Inference did not finish normally; analysis not run' }
& C:\SceneGraph\.local\sgg-env\Scripts\python.exe experiments/014/analyze_v2.py
if ($LASTEXITCODE -ne 0) { throw 'Analysis failed' }
git add -- experiments/014/analysis_v2.json experiments/014/RESULTS_v2.md
if ($LASTEXITCODE -ne 0) { throw 'Analysis staging failed' }
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Analyze scene graph comparison and failure cases' --only -- experiments/014/analysis_v2.json experiments/014/RESULTS_v2.md
if ($LASTEXITCODE -ne 0) { throw 'Analysis commit failed' }
Write-Output 'ANALYSIS_FINISHED'
