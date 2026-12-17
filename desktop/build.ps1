# See ../EXCEPTION for the Microsoft WebView2 SDK Linking Exception under GPLv3 section 7.
# Run in a Developer PowerShell with MSVC x64, Windows SDK, rc.exe on PATH.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Sdk,
    [string]$Root = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
)
$ErrorActionPreference = "Stop"
$Root = [IO.Path]::GetFullPath($Root)
$native = Join-Path ([IO.Path]::GetFullPath($Sdk)) 'build\native'
$includes = Join-Path $native 'include'
$loader = Join-Path $native 'x64\WebView2LoaderStatic.lib'
$build = Join-Path $Root '02-Runtime\build'
New-Item -ItemType Directory -Path $build -Force | Out-Null
$env:TEMP = $build
$env:TMP = $build
Push-Location -LiteralPath $PSScriptRoot
try {
    $res = Join-Path $build "app.res"
    $obj = Join-Path $build "main.obj"
    $exe = Join-Path $Root 'PictLark.exe'
    & rc.exe /nologo /fo $res app.rc
    if ($LASTEXITCODE) { throw 'Resource build failed.' }
    & cl.exe /nologo /EHsc /W3 /utf-8 /std:c++17 /DUNICODE /D_UNICODE /MT /O2 /I $includes main.cpp "/Fo$obj" "/Fe$exe" $res $loader /link /SUBSYSTEM:WINDOWS /DYNAMICBASE /NXCOMPAT user32.lib gdi32.lib comdlg32.lib shell32.lib shlwapi.lib dwmapi.lib ole32.lib version.lib advapi32.lib
    if ($LASTEXITCODE) { throw 'Desktop build failed.' }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'PictLark Web.cmd') -Destination $Root -Force
} finally {
    Pop-Location
}
