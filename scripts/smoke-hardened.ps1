# Python runs the same checks on Windows, macOS and Linux.
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot '../tests/live.py'
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python $script
} else {
    & py -3 $script
}
if ($LASTEXITCODE -ne 0) { throw 'Clinic API checks failed.' }
