$ErrorActionPreference = 'Stop'

Write-Host '========================================' -ForegroundColor Cyan
Write-Host '  停止世界遗产项目后端/前端' -ForegroundColor Cyan
Write-Host '========================================' -ForegroundColor Cyan

foreach ($port in @(8001, 8089)) {
    $conns = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if (-not $conns) {
        Write-Host "端口 $port 当前没有运行中的项目进程。" -ForegroundColor DarkGray
        continue
    }
    $pids = $conns | Select-Object -ExpandProperty OwningProcess | Sort-Object -Unique
    foreach ($processId in $pids) {
        try {
            $proc = Get-Process -Id $processId -ErrorAction Stop
            Stop-Process -Id $processId -Force -ErrorAction Stop
            Write-Host "已停止端口 $port 的进程：$($proc.ProcessName) (PID $processId)" -ForegroundColor Green
        } catch {
            Write-Host "停止端口 $port 的进程失败（PID $processId）：$($_.Exception.Message)" -ForegroundColor Red
        }
    }
}

Write-Host ''
Write-Host 'Neo4j、MySQL、Redis 保持运行；下次启动脚本会跳过已在运行的服务。' -ForegroundColor Yellow
