$ErrorActionPreference='Stop'
Set-Location 'C:\SceneGraph'
$python='C:\SceneGraph\.local\sgg-env\Scripts\python.exe'
if (Get-Process -Id 29356 -ErrorAction SilentlyContinue) { Wait-Process -Id 29356 }
if (Test-Path experiments/014/runs/pairs_smoke) { git add -- experiments/014/runs/pairs_smoke; git -c user.name=Codex -c user.email=codex@localhost commit -m 'Preserve earlier pair smoke' --only -- experiments/014/runs/pairs_smoke }
& $python experiments/014/run_full_image_v2.py --smoke --limit 1
$smokeExit=$LASTEXITCODE
git add -- experiments/014/runs/full_smoke_v3
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record raised-limit full-image smoke' --only -- experiments/014/runs/full_smoke_v3
if ($smokeExit -ne 0) { throw 'Full-image smoke process failed' }
& $python -c "import pathlib,json; p=pathlib.Path('experiments/014/runs/full_smoke_v3'); a=list(p.glob('*/*-*.json')); assert len(a)==4 and all(json.loads(f.read_text(encoding='utf8'))['status']=='ok' for f in a)"
if ($LASTEXITCODE -ne 0) { throw 'Full-image smoke validation failed' }
& $python experiments/014/run_full_image_v2.py
$runExit=$LASTEXITCODE
git add -- experiments/014/runs/full_image_v2
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record raised-limit full-image results' --only -- experiments/014/runs/full_image_v2
if ($runExit -ne 0) { throw 'Full-image run failed' }
& $python experiments/014/run_pairs_v2.py --smoke
$smokeExit=$LASTEXITCODE
git add -- experiments/014/runs/pairs_smoke_v2
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record raised-limit pair smoke' --only -- experiments/014/runs/pairs_smoke_v2
if ($smokeExit -ne 0) { throw 'Pair smoke failed; full pair run not started' }
& $python experiments/014/run_pairs_v2.py
$runExit=$LASTEXITCODE
git add -- experiments/014/runs/pairs_v2
git -c user.name=Codex -c user.email=codex@localhost commit -m 'Record raised-limit pair results' --only -- experiments/014/runs/pairs_v2
if ($runExit -ne 0) { throw 'Pair run failed; partial outputs saved' }
Write-Output 'PAIR_RUN_FINISHED'
