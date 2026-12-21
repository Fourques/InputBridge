# Run on a clean, disposable Windows x64 build machine.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
Set-Location $root
$version = python -c "from inputbridge import __version__; print(__version__)"
if ($LASTEXITCODE -ne 0 -or $version -notmatch '^\d+\.\d+\.\d+([a-z0-9.]+)?$') { throw 'Version unavailable' }
$core = Join-Path $env:RUNNER_TEMP 'ibcore'
$engine = Join-Path $core 'windows-dev\local\engine'
$work = Join-Path $env:RUNNER_TEMP 'win-package'
$tree = Join-Path $work 'dist\InputBridge'
$out = Join-Path $work 'results'
$install = Join-Path $work 'Test 安装'
New-Item -ItemType Directory -Path $out | Out-Null
$env:INPUTBRIDGE_PACKAGE_ENGINE_DIR = $engine
$env:INPUTBRIDGE_PACKAGE_DESKFLOW_SOURCE = Join-Path $core 'deskflow-checkout'
# App-local fallback for Windows installations without Simplified Chinese fonts.
$fonts = New-Item -ItemType Directory -Path "$work\fonts"
$base = 'https://raw.githubusercontent.com/notofonts/noto-cjk/f8d157532fbfaeda587e826d4cd5b21a49186f7c/Sans'
$expected = @{
    'OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf' = '2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b'
    'LICENSE' = '6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2'
}
foreach ($entry in $expected.GetEnumerator()) {
    $target = Join-Path $fonts.FullName (Split-Path $entry.Key -Leaf)
    Invoke-WebRequest "$base/$($entry.Key)" -OutFile $target -MaximumRetryCount 3
    if ((Get-FileHash $target).Hash -ne $entry.Value) { throw 'Unexpected font or license digest' }
}
python -m PyInstaller --clean --noconfirm --distpath "$work\dist" --workpath "$work\freeze" packaging/macos.spec
if ($LASTEXITCODE -ne 0) { throw 'Freeze failed' }
Copy-Item $engine "$tree\_internal\engine" -Recurse
Copy-Item 'inputs\vcpkg\installed\x64-windows\share\openssl\copyright' "$tree\_internal\licenses\OpenSSL.txt"
Copy-Item $fonts.FullName "$tree\_internal\fonts" -Recurse
$manifest = Get-Content "$tree\_internal\engine\qt\inputbridge-engine-qt.json" -Raw | ConvertFrom-Json
if ($manifest.mimetype_database -ne $false) { throw 'Unexpected core Qt configuration' }
Get-ChildItem -LiteralPath $tree -File -Recurse | Sort-Object FullName | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath($tree, $_.FullName)
    $digest = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower()
    "$digest  $relative"
} | Set-Content "$out\windows-files.sha256" -Encoding utf8
python -m pip freeze | Set-Content "$out\windows-python.txt" -Encoding utf8
$iscc = Get-Item 'C:\Program Files (x86)\Inno Setup *\ISCC.exe' | Sort-Object FullName -Descending | Select-Object -First 1
& $iscc.FullName /Qp "/DTree=$tree" "/DAppVersion=$version" "/O$out" packaging/windows.iss
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup failed' }
function Invoke-Checked([string]$file, [string]$arguments) {
    $process = Start-Process $file -ArgumentList $arguments -PassThru
    if (-not $process.WaitForExit(90000)) {
        $process.Kill()
        throw "Timeout running $file"
    }
    if ($process.ExitCode -ne 0) { throw "$file failed with $($process.ExitCode)" }
}
$setup = (Get-Item "$out\InputBridge-$version-windows-x64.exe").FullName
$commit = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $commit -notmatch '^[a-f0-9]{40}$') { throw 'Source commit unavailable' }
$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
Invoke-Checked $setup "$flags /DIR=""$install"""
try {
    foreach ($file in @('_internal\licenses\InputBridge\LICENSE','_internal\licenses\DeskflowCore\LICENSE','_internal\engine\inputbridge-core.exe')) {
        if (-not (Test-Path "$install\$file")) { throw "Missing $file" }
    }
    # Verify an in-place reinstall before testing the installed files.
    Invoke-Checked $setup "$flags /DIR=""$install"""
    $env:QT_QPA_PLATFORM='offscreen'
    Invoke-Checked "$install\_internal\engine\inputbridge-core.exe" '--version'
    foreach ($lang in @('en','zh')) {
        $png = "$out\preview-$lang.png"
        Invoke-Checked "$install\InputBridge.exe" "--language $lang --preview ""$png"""
        if ((Get-Item $png).Length -lt 5000) { throw 'Preview missing or too small' }
    }
    if ((Get-FileHash "$out\preview-en.png").Hash -eq (Get-FileHash "$out\preview-zh.png").Hash) { throw 'Language switch failed' }
} finally {
    Invoke-Checked "$install\unins000.exe" $flags
}
if (Test-Path "$install\InputBridge.exe") { throw 'Uninstall incomplete' }
[ordered]@{
    version = $version
    commit = $commit
    installer = (Split-Path $setup -Leaf)
    architecture = 'x64'
    signature = (Get-AuthenticodeSignature $setup).Status.ToString()
} | ConvertTo-Json | Set-Content "$out\build-info.json" -Encoding utf8
$hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
"$hash  $(Split-Path $setup -Leaf)`n" | Set-Content "$out\SHA256SUMS" -NoNewline -Encoding ascii
