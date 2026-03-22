# Musical Turing Test — One-click launcher
# Right-click → "Run with PowerShell" or just double-click

$port = 8000
$url = "http://localhost:$port"

# Move to the project folder (wherever this script lives)
Set-Location $PSScriptRoot

Write-Host ""
Write-Host "  Musical Turing Test" -ForegroundColor Magenta
Write-Host "  ===================" -ForegroundColor DarkGray
Write-Host ""

# Kill any existing server on this port
$existing = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "  Stopping existing server on port $port..." -ForegroundColor Yellow
    $existing | ForEach-Object {
        Stop-Process -Id (Get-Process -Id $_.OwningProcess).Id -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 1
}

# Start the server in the background
Write-Host "  Starting server at $url" -ForegroundColor Cyan
$server = Start-Process python -ArgumentList "-m", "http.server", $port -PassThru -WindowStyle Hidden

# Give the server a moment to start
Start-Sleep -Seconds 1

# Open browser
Write-Host "  Opening browser..." -ForegroundColor Cyan
Start-Process $url

Write-Host ""
Write-Host "  Game is running! Press Ctrl+C to stop." -ForegroundColor Green
Write-Host ""

# Wait for Ctrl+C, then clean up
try {
    Wait-Process -Id $server.Id
} finally {
    if (!$server.HasExited) {
        Stop-Process -Id $server.Id -Force
    }
    Write-Host "  Server stopped." -ForegroundColor Yellow
}
