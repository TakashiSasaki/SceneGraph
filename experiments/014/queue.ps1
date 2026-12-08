$ErrorActionPreference = 'Stop'
Set-Location 'C:\SceneGraph'
$python = 'C:\SceneGraph\.local\sgg-env\Scripts\python.exe'
$firstPid = [int](Get-Content 'experiments/014/full_image.pid')
if (Get-Process -Id $firstPid -ErrorAction SilentlyContinue) { Wait-Process -Id $firstPid }
$files = @(Get-ChildItem 'experiments/014/runs/full_image' -Recurse -File | Where-Object { $_.Name -match '-(direct|description)\.json$' })
if ($files.Count -ne 160) { throw "First stage incomplete: $($files.Count)/160; follow-up not started" }
git add -- experiments/014/runs/full_image experiments/014/full_image.stdout.log experiments/014/full_image.stderr.log
if ($LASTEXITCODE -ne 0) { throw 'git add first stage failed' }
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record full-image inference outputs' --only -- experiments/014/runs/full_image experiments/014/full_image.stdout.log experiments/014/full_image.stderr.log
if ($LASTEXITCODE -ne 0) { throw 'git commit first stage failed' }
& $python experiments/014/run_pairs.py --smoke
$smokeExit = $LASTEXITCODE
git add -- experiments/014/runs/pairs_smoke
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record pairwise inference smoke test' --only -- experiments/014/runs/pairs_smoke
if ($smokeExit -ne 0) { throw "Pair smoke failed exit=$smokeExit; full run not started" }
& $python experiments/014/run_pairs.py
$runExit = $LASTEXITCODE
git add -- experiments/014/runs/pairs
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record pairwise inference outputs' --only -- experiments/014/runs/pairs
if ($runExit -ne 0) { throw "Pair run failed exit=$runExit; partial results committed" }
Write-Output 'PAIR_RUN_FINISHED'
