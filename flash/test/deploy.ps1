# End-to-end deploy + audio verification for the RP2350-Touch-LCD-3.49.
$ErrorActionPreference = 'Continue'
Set-Location "C:\Users\gopin\Downloads\Waveshare-master\Waveshare-master\flash\board-files"

function MP {
    # 'resume' = no soft reset on connect, so the on-board main.py never
    # restarts mid-session and can't race the transfer protocol.
    param([string[]]$MpArgs)
    $out = ''
    foreach ($try in 1..6) {
        $out = & python -m mpremote connect COM20 resume @MpArgs 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0) { return $out.TrimEnd() }
        if ($out -notmatch 'failed to access') { return "FAIL($LASTEXITCODE): $($out.TrimEnd())" }
        Start-Sleep -Seconds 3
    }
    return "FAIL(port busy after retries): $($out.TrimEnd())"
}

'== 1. remove stale main.py =='
MP @('exec', "import os`ntry:`n    os.remove('main.py')`nexcept OSError:`n    pass`nprint('clean')")

'== 2. upload libraries =='
MP @('fs', 'cp', 'demo.py', 'clockapp.py', 'player.py', 'gfx.py', 'fontdata.py', 'es8311.py', 'sdcard.py', 'pcf85063a.py', 'lcd.py', 'touch.py', 'battery.py', 'qmi.py', 'sd.py', 'frames.py', ':')

'== 3. codec + SD card test =='
$probe = MP @('exec', @'
from es8311 import ES8311
c = ES8311()
print('CODEC OK')
import player, os
player.mount_sd()
print('SD root:', os.listdir('/sd'))
print('TRACKS:', player.find_tracks())
print('MP3S:', [f for f in os.listdir('/sd') if f.lower().endswith('.mp3')])
'@)
$probe

'== 4. test tone (only if no WAVs found) =='
if ($probe -match 'TRACKS: \[\]') {
    MP @('run', '..\test\make_tone.py')
} else {
    'skipped - WAV files already on card'
}

'== 5. playback test (~2s audible) =='
MP @('run', '..\test\test_play.py')

'== 6. install main.py, verify, reboot =='
MP @('fs', 'cp', 'main.py', ':', '+', 'fs', 'ls', ':', '+', 'reset')

'DEPLOY DONE'
