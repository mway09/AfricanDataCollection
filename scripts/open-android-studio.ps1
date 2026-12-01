$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$androidProject = Join-Path $project 'android'
$preferences = Join-Path $project 'data\android-user\.android'
$studio = Join-Path $env:ProgramFiles 'Android\Android Studio\bin\studio64.exe'

if (-not (Test-Path $studio)) {
    throw "Android Studio was not found at '$studio'. Open the android folder manually after setting ANDROID_USER_HOME to '$preferences'."
}
if (Get-Process -Name studio64 -ErrorAction SilentlyContinue) {
    throw 'Close all Android Studio windows, then run this script again so the IDE receives the corrected Android settings path.'
}

New-Item -ItemType Directory -Force -Path $preferences | Out-Null
$env:ANDROID_USER_HOME = $preferences
Remove-Item Env:ANDROID_SDK_HOME -ErrorAction SilentlyContinue
Remove-Item Env:ANDROID_PREFS_ROOT -ErrorAction SilentlyContinue
Start-Process -FilePath $studio -ArgumentList @($androidProject)
