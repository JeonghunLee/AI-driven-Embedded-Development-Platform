# Give the USB devices of this PC to WSL, after each restart of the PC or of WSL. Safe to run again.
# It takes every device that you have shared once as administrator: usbipd bind --busid <id>. No others are touched.
if (-not (Get-Command usbipd -ErrorAction SilentlyContinue)) {
    Write-Host "Error: usbipd is not installed: https://github.com/dorssel/usbipd-win/releases"
    exit 1
}

function Get-Shared {
    $devices = (usbipd state | Out-String | ConvertFrom-Json).Devices
    @($devices | Where-Object { $_.BusId -and $_.PersistedGuid })
}

function Get-UsbId($device) {
    if ($device.InstanceId -match 'VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') { "$($Matches[1]):$($Matches[2])".ToLower() } else { "unknown" }
}

$shared = Get-Shared
if ($shared.Count -eq 0) {
    Write-Host "No USB device is shared. Look for its BUSID, and share it once in a PowerShell as administrator:"
    Write-Host "  usbipd list"
    Write-Host "  usbipd bind --busid <id>"
    exit 1
}

wsl.exe --exec true  # a device can only be attached while WSL runs
foreach ($device in $shared) {
    $name = "$($device.BusId)  $(Get-UsbId $device)"
    if ($device.ClientIPAddress) {
        Write-Host "$name  is already attached"
        continue
    }
    # One after another, and each one checked: two USB operations at once have already crashed a PC.
    usbipd attach --wsl --busid $device.BusId 2>&1 | Out-Null
    $attached = $false
    for ($i = 0; $i -lt 10 -and -not $attached; $i++) {
        Start-Sleep -Milliseconds 500
        $attached = [bool](Get-Shared | Where-Object { $_.BusId -eq $device.BusId -and $_.ClientIPAddress })
    }
    if (-not $attached) {
        Write-Host "Error: $name was not attached, so no further device was tried. Close the programs that use it, such as a serial monitor."
        Write-Host "  See why: usbipd attach --wsl --busid $($device.BusId)"
        exit 1
    }
    Write-Host "$name  attached"
}
Write-Host "Done. Windows cannot use these devices until WSL stops or the PC restarts. See them on the server: lnxdev-cli status"
