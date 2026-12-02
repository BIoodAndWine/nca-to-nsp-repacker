$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path $python)) {
    py -3.13 -m venv .venv
    if ($LASTEXITCODE) { throw 'Virtual environment failed' }
}
& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }

# Include the exact runtime licenses from the build environment.
& $python -c "from pathlib import Path; import sys, importlib.metadata as m; d=m.distribution('pyinstaller'); p=Path(sys.base_prefix); licenses=[('Python and bundled components',p/'LICENSE.txt'),('Tcl/Tk',p/'tcl/tk8.6/license.terms'),('PyInstaller',d.locate_file(next(x for x in d.files if str(x).endswith('licenses/COPYING.txt'))))]; Path('THIRD_PARTY_NOTICES.txt').write_text('\n\n'.join(title+'\n'+path.read_text(encoding='utf-8') for title,path in licenses),encoding='utf-8')"
if ($LASTEXITCODE) { throw 'License collection failed' }

& $python -B -m unittest -v
if ($LASTEXITCODE) { throw 'Tests failed' }
& $python -B app.py --self-test
if ($LASTEXITCODE) { throw 'Source self-test failed' }
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name NCA-to-NSP-Repacker --icon assets/icon.ico --add-data 'assets/icon.png:assets' --add-data 'LEGAL.md:.' --add-data 'LICENSE:.' --add-data 'THIRD_PARTY_NOTICES.txt:.' app.py
if ($LASTEXITCODE) { throw 'Build failed' }

$exe = Join-Path $PSScriptRoot 'dist\NCA-to-NSP-Repacker.exe'
$test = Start-Process -FilePath $exe -ArgumentList '--self-test' -PassThru
if (!$test.WaitForExit(60000)) { $test.Kill(); throw 'Executable self-test timed out' }
if ($test.ExitCode -ne 0) { throw "Executable self-test failed: $($test.ExitCode)" }
Write-Output 'Executable self-test passed.'
"{0}  {1}" -f (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower(), (Split-Path $exe -Leaf) | Set-Content dist/SHA256SUMS.txt -Encoding ascii
