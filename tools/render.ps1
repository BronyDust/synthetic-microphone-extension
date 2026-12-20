# Renders text.txt to audio/capital.wav with the built-in Windows speech synthesizer (SAPI).
# No non-ASCII literals here: Windows PowerShell 5.1 reads BOM-less scripts as ANSI.
param(
    [string]$Voice = '',
    [int]$Rate = 0,
    [switch]$ListVoices
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

$root = Split-Path -Parent $PSScriptRoot
$outDir = Join-Path $root 'audio'
$outFile = Join-Path $outDir 'capital.wav'

Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $synth.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo }

if ($ListVoices) {
    $voices | ForEach-Object { '{0} | {1} | {2}' -f $_.Name, $_.Culture, $_.Gender }
    exit 0
}

if (-not $Voice) {
    $Voice = ($voices | Where-Object { $_.Culture.Name -like 'ru-*' } | Select-Object -First 1).Name
}
if (-not $Voice) {
    $Voice = ($voices | Select-Object -First 1).Name
    Write-Warning 'No Russian voice installed. Falling back to the default voice, the audio will likely be unusable. Pass -Voice to pick one.'
}

$text = (Get-Content -Path (Join-Path $root 'text.txt') -Encoding UTF8 -Raw).Trim()

$synth.SelectVoice($Voice)
$synth.Rate = $Rate

New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$synth.SetOutputToWaveFile($outFile)
$synth.Speak($text)
$synth.SetOutputToNull()
$synth.Dispose()

'Voice: {0}' -f $Voice
'File:  {0}' -f $outFile
'Size:  {0:N0} bytes' -f (Get-Item $outFile).Length
