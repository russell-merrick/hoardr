# Start Hoardr if it is not already up, then open it in an app window.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

function Test-HoarderPort {
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $tcp.BeginConnect("127.0.0.1", 8770, $null, $null)
        if (-not $iar.AsyncWaitHandle.WaitOne(120, $false)) {
            return $false
        }
        $tcp.EndConnect($iar)
        return $true
    } catch {
        return $false
    } finally {
        $tcp.Close()
    }
}

function Get-HoarderStatus {
    if (-not (Test-HoarderPort)) {
        return $null
    }
    try {
        $request = [System.Net.WebRequest]::Create("http://127.0.0.1:8770/api/status")
        $request.Timeout = 450
        $request.Method = "GET"
        $response = $request.GetResponse()
        try {
            $reader = New-Object System.IO.StreamReader($response.GetResponseStream(), [System.Text.Encoding]::UTF8)
            $body = $reader.ReadToEnd()
            $reader.Close()
            return ($body | ConvertFrom-Json)
        } finally {
            $response.Close()
        }
    } catch {
        return $null
    }
}

function Stop-StaleHoarder($status) {
    $targetPid = $null
    if ($status -and $status.pid) {
        $targetPid = [int]$status.pid
    } else {
        try {
            $conn = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8770 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($conn -and $conn.OwningProcess) {
                $targetPid = [int]$conn.OwningProcess
            }
        } catch {}
    }
    if (-not $targetPid) {
        return $false
    }
    try {
        $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
        if ($proc -and $proc.ProcessName -match "^pythonw?$") {
            Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
            $deadline = (Get-Date).AddMilliseconds(2500)
            while ((Get-Date) -lt $deadline) {
                if (-not (Test-HoarderPort)) { break }
                Start-Sleep -Milliseconds 50
            }
            return (-not (Test-HoarderPort))
        }
    } catch {}
    return $false
}

function Show-Fail([string]$message) {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show($message, "Hoardr") | Out-Null
}

$status = Get-HoarderStatus
$alreadyUp = $null -ne $status
if ($alreadyUp) {
    # If Python source files changed since the background server started, restart it automatically.
    $latestPy = Get-ChildItem -Path (Join-Path $root "hoarder") -Recurse -Filter "*.py" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    $latestPyEpoch = if ($latestPy) { ([DateTimeOffset]$latestPy.LastWriteTimeUtc).ToUnixTimeSeconds() } else { 0 }
    $serverMtime = if ($null -ne $status.code_mtime) { [double]$status.code_mtime } else { 0 }
    if ($serverMtime -le 0 -or $latestPyEpoch -gt ($serverMtime + 1)) {
        if (Stop-StaleHoarder $status) {
            $alreadyUp = $false
        }
    }
}

if (-not $alreadyUp) {
    $python = $null
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        $pythonw = Join-Path (Split-Path $cmd.Source) "pythonw.exe"
        if (Test-Path $pythonw) { $python = $pythonw } else { $python = $cmd.Source }
    }
    if (-not $python) {
        Show-Fail "Python was not found on PATH, so Hoardr could not start."
        exit 1
    }
    $log = Join-Path $env:TEMP "hoarder-launch.log"
    $err = Join-Path $env:TEMP "hoarder-launch.err"
    $env:PYTHONIOENCODING = "utf-8"
    Start-Process -FilePath $python -ArgumentList "-m","hoarder" -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError $err
}

$edge = @(
    "$env:ProgramFiles (x86)\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $edge) {
    Show-Fail "Microsoft Edge was not found, so the Hoardr window could not open."
    exit 1
}

$targetUrl = "http://127.0.0.1:8770"
if (-not $alreadyUp) {
    $splashPath = Join-Path $root "hoarder\static\splash.html"
    if (Test-Path $splashPath) {
        $targetUrl = ([System.Uri]$splashPath).AbsoluteUri + "?port=8770"
    }
}

$profile = Join-Path $env:LOCALAPPDATA "Hoardr\browser-profile"
New-Item -ItemType Directory -Force -Path $profile | Out-Null
$edgeArgs = "--app=$targetUrl --user-data-dir=`"$profile`" --disable-extensions --no-first-run --no-default-browser-check"

$wantFullscreen = $false
$wantMaximized = $false
$win32Rect = $null
$winArgs = $null

$winStateFile = Join-Path $env:LOCALAPPDATA "Hoardr\window-state.json"
if (Test-Path $winStateFile) {
    try {
        $ws = Get-Content -Path $winStateFile -Raw -ErrorAction Stop | ConvertFrom-Json
        if ($ws.win32_rect -and $null -ne $ws.win32_rect.left -and $null -ne $ws.win32_rect.right -and $null -ne $ws.win32_rect.top -and $null -ne $ws.win32_rect.bottom) {
            $rw = [int]$ws.win32_rect.right - [int]$ws.win32_rect.left
            $rh = [int]$ws.win32_rect.bottom - [int]$ws.win32_rect.top
            if ($rw -ge 320 -and $rh -ge 240) {
                $win32Rect = @{
                    left   = [int]$ws.win32_rect.left
                    top    = [int]$ws.win32_rect.top
                    right  = [int]$ws.win32_rect.right
                    bottom = [int]$ws.win32_rect.bottom
                }
            }
        }
        if ($ws.fullscreen) {
            $wantFullscreen = $true
            $winArgs = "--start-fullscreen"
        } elseif ($ws.maximized) {
            $wantMaximized = $true
            $winArgs = "--start-maximized"
        } elseif ($ws.width -ge 320 -and $ws.height -ge 240) {
            $winArgs = "--window-size=$($ws.width),$($ws.height)"
            if ($null -ne $ws.left -and $null -ne $ws.top) {
                $winArgs += " --window-position=$($ws.left),$($ws.top)"
            }
        }
    } catch {}
}

if (-not $winArgs) {
    $prefs = Join-Path $profile "Default\Preferences"
    if (Test-Path $prefs) {
        try {
            $pjson = Get-Content -Path $prefs -Raw -ErrorAction Stop | ConvertFrom-Json
            $place = $null
            if ($pjson.browser -and $pjson.browser.app_window_placement) {
                foreach ($prop in $pjson.browser.app_window_placement.PSObject.Properties) {
                    if ($prop.Name -like "*127.0.0.1*" -or $prop.Name -like "*localhost*") {
                        $place = $prop.Value
                        break
                    }
                    if (-not $place) { $place = $prop.Value }
                }
            }
            if (-not $place -and $pjson.browser -and $pjson.browser.window_placement) {
                $place = $pjson.browser.window_placement
            }
            if ($place) {
                if ($null -ne $place.left -and $null -ne $place.right -and $null -ne $place.top -and $null -ne $place.bottom) {
                    $w = [int]($place.right - $place.left)
                    $h = [int]($place.bottom - $place.top)
                    if ($w -ge 320 -and $h -ge 240) {
                        $win32Rect = @{
                            left   = [int]$place.left
                            top    = [int]$place.top
                            right  = [int]$place.right
                            bottom = [int]$place.bottom
                        }
                    }
                }
                if ($place.maximized) {
                    $wantMaximized = $true
                    $winArgs = "--start-maximized"
                } elseif ($win32Rect) {
                    $w = $win32Rect.right - $win32Rect.left
                    $h = $win32Rect.bottom - $win32Rect.top
                    $winArgs = "--window-size=$w,$h --window-position=$($win32Rect.left),$($win32Rect.top)"
                }
            }
        } catch {}
    }
}

if (-not $winArgs) {
    $winArgs = "--window-size=1280,800"
}
$edgeArgs += " $winArgs"

$beforeHandles = New-Object 'System.Collections.Generic.HashSet[Int64]'
try {
    Get-Process -Name msedge, chrome -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.MainWindowHandle -ne [IntPtr]::Zero) {
            [void]$beforeHandles.Add([Int64]$_.MainWindowHandle)
        }
    }
} catch {}

if ($wantMaximized -and -not $wantFullscreen) {
    $edgeProc = Start-Process -FilePath $edge -ArgumentList $edgeArgs -WindowStyle Maximized -PassThru
} else {
    $edgeProc = Start-Process -FilePath $edge -ArgumentList $edgeArgs -PassThru
}

# Edge --app= ignores --start-maximized and often overrides --window-size with cached Preferences,
# so apply the saved Win32 placement directly once the new window handle appears.
if ($wantMaximized -or $wantFullscreen -or $null -ne $win32Rect) {
    try {
        Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class HoarderWin32 {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    [StructLayout(LayoutKind.Sequential)]
    public struct POINT { public int X; public int Y; }

    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }

    [StructLayout(LayoutKind.Sequential)]
    public struct WINDOWPLACEMENT {
        public int length;
        public int flags;
        public int showCmd;
        public POINT ptMinPosition;
        public POINT ptMaxPosition;
        public RECT rcNormalPosition;
    }

    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool GetWindowPlacement(IntPtr hWnd, ref WINDOWPLACEMENT lpwndpl);
    [DllImport("user32.dll")] public static extern bool SetWindowPlacement(IntPtr hWnd, ref WINDOWPLACEMENT lpwndpl);

    public static IntPtr FindWindow(uint targetPid, HashSet<long> ignoreHandles) {
        IntPtr found = IntPtr.Zero;
        EnumWindows((hWnd, lParam) => {
            if (!IsWindowVisible(hWnd)) return true;
            if (ignoreHandles != null && ignoreHandles.Contains(hWnd.ToInt64())) return true;
            var cls = new StringBuilder(64);
            GetClassName(hWnd, cls, cls.Capacity);
            if (cls.ToString() != "Chrome_WidgetWin_1") return true;
            uint pid;
            GetWindowThreadProcessId(hWnd, out pid);
            var title = new StringBuilder(256);
            GetWindowText(hWnd, title, title.Capacity);
            string low = title.ToString().Trim().ToLowerInvariant();
            if ((targetPid != 0 && pid == targetPid) || low == "hoardr" || low.Contains("127.0.0.1:8770") || low.Contains("splash.html")) {
                found = hWnd;
                return false;
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    public static void ApplyPlacement(IntPtr hWnd, int showCmd, bool hasRect, int left, int top, int right, int bottom) {
        if (hasRect) {
            var wp = new WINDOWPLACEMENT();
            wp.length = Marshal.SizeOf(typeof(WINDOWPLACEMENT));
            if (GetWindowPlacement(hWnd, ref wp)) {
                wp.showCmd = showCmd;
                wp.rcNormalPosition.Left = left;
                wp.rcNormalPosition.Top = top;
                wp.rcNormalPosition.Right = right;
                wp.rcNormalPosition.Bottom = bottom;
                SetWindowPlacement(hWnd, ref wp);
                return;
            }
        }
        ShowWindow(hWnd, showCmd);
    }
}
"@ -ErrorAction Stop

        $targetPid = if ($edgeProc) { [uint32]$edgeProc.Id } else { [uint32]0 }
        $hwnd = [IntPtr]::Zero
        $deadline = (Get-Date).AddMilliseconds(6000)
        while ((Get-Date) -lt $deadline) {
            $hwnd = [HoarderWin32]::FindWindow($targetPid, $beforeHandles)
            if ($hwnd -ne [IntPtr]::Zero) { break }
            Start-Sleep -Milliseconds 40
        }

        if ($hwnd -ne [IntPtr]::Zero) {
            $hasRect = $null -ne $win32Rect
            $rL = if ($hasRect) { $win32Rect.left } else { 0 }
            $rT = if ($hasRect) { $win32Rect.top } else { 0 }
            $rR = if ($hasRect) { $win32Rect.right } else { 0 }
            $rB = if ($hasRect) { $win32Rect.bottom } else { 0 }

            if ($wantFullscreen) {
                [void][HoarderWin32]::SetForegroundWindow($hwnd)
            } elseif ($wantMaximized) {
                [HoarderWin32]::ApplyPlacement($hwnd, 3, $hasRect, $rL, $rT, $rR, $rB)
                Start-Sleep -Milliseconds 180
                if (-not [HoarderWin32]::IsZoomed($hwnd)) {
                    [void][HoarderWin32]::ShowWindow($hwnd, 3)
                }
                [void][HoarderWin32]::SetForegroundWindow($hwnd)
            } elseif ($hasRect) {
                [HoarderWin32]::ApplyPlacement($hwnd, 1, $true, $rL, $rT, $rR, $rB)
                Start-Sleep -Milliseconds 180
                if ([HoarderWin32]::IsZoomed($hwnd)) {
                    [HoarderWin32]::ApplyPlacement($hwnd, 1, $true, $rL, $rT, $rR, $rB)
                }
            }
        }
    } catch {}
}
