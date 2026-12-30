param(
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backendDir = Join-Path $root 'backend'
$frontendDir = Join-Path $root 'frontend'
$logDir = Join-Path $root 'logs'
$python = 'E:\AI_path\shixi\.venv\Scripts\python.exe'
$neo4jDir = 'C:\Users\a\.Neo4jDesktop2\Data\dbmss\dbms-79e01bc9-d15a-4c8e-b1e4-b78db1dabc69'
$neo4jBat = Join-Path $neo4jDir 'bin\neo4j.bat'

New-Item -ItemType Directory -Path $logDir -Force | Out-Null

function Test-Port {
    param([int]$Port)
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Wait-Port {
    param([int]$Port, [int]$Seconds)
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Port $Port) { return $true }
        Start-Sleep -Milliseconds 800
    }
    return $false
}

Write-Host '========================================' -ForegroundColor Cyan
Write-Host '  世界遗产时空图谱智能体 - 一键启动' -ForegroundColor Cyan
Write-Host '========================================' -ForegroundColor Cyan

# MySQL 和 Redis 是 Windows 服务，通常开机自动运行
foreach ($svcName in @('MySQL80', 'Redis')) {
    $svc = Get-Service -Name $svcName -ErrorAction SilentlyContinue
    if (-not $svc) {
        Write-Host "注意：没有找到服务 $svcName" -ForegroundColor Yellow
        continue
    }
    if ($svc.Status -ne 'Running') {
        Write-Host "正在启动服务 $svcName ..." -ForegroundColor Yellow
        try {
            Start-Service -Name $svcName -ErrorAction Stop
        } catch {
            Write-Host "无法启动服务 $svcName。请用【管理员身份】打开 PowerShell 执行：Start-Service $svcName" -ForegroundColor Red
        }
    }
}
if (-not (Test-Port 3306)) {
    Write-Host '警告：MySQL 3306 未监听，登录和历史功能会不可用。' -ForegroundColor Yellow
}
if (-not (Test-Port 6379)) {
    Write-Host '警告：Redis 6379 未监听，邮箱验证码功能会不可用。' -ForegroundColor Yellow
}

# Neo4j
if (-not (Test-Port 7687)) {
    if (-not (Test-Path -LiteralPath $neo4jBat)) {
        throw "找不到 Neo4j 启动文件：$neo4jBat"
    }
    Write-Host '正在启动 Neo4j，首次约需要 10~30 秒...' -ForegroundColor Yellow
    Start-Process -FilePath $neo4jBat -ArgumentList 'console' -WorkingDirectory $neo4jDir -WindowStyle Hidden | Out-Null
}
if (Wait-Port 7687 120) {
    Write-Host 'Neo4j 7687 已就绪' -ForegroundColor Green
} else {
    throw 'Neo4j 启动超时，请检查 Neo4j 实例或 Desktop 状态。'
}

# 后端 8001
if (Test-Port 8001) {
    Write-Host '后端 8001 已在运行，跳过启动。' -ForegroundColor DarkGray
} else {
    if (-not (Test-Path -LiteralPath (Join-Path $backendDir 'main.py'))) {
        throw '找不到 backend\main.py，请确认脚本放在 heritage_agent 目录。'
    }
    if (-not (Test-Path -LiteralPath $python)) {
        throw "找不到 Python：$python"
    }
    Write-Host '正在启动后端 8001 ...' -ForegroundColor Yellow
    $backendOut = Join-Path $logDir 'backend.out.log'
    $backendErr = Join-Path $logDir 'backend.err.log'
    Start-Process -FilePath $python `
        -ArgumentList @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8001') `
        -WorkingDirectory $backendDir -WindowStyle Hidden `
        -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr | Out-Null
    if (-not (Wait-Port 8001 60)) {
        Write-Host '后端启动失败，最近错误日志：' -ForegroundColor Red
        if (Test-Path -LiteralPath $backendErr) {
            Get-Content -LiteralPath $backendErr -Tail 20 | Write-Host
        }
        throw '后端 8001 未启动成功。'
    }
    Write-Host '后端 8001 已就绪' -ForegroundColor Green
}

# 前端 8089
if (Test-Port 8089) {
    Write-Host '前端 8089 已在运行，跳过启动。' -ForegroundColor DarkGray
} else {
    Write-Host '正在启动前端 8089 ...' -ForegroundColor Yellow
    $frontendOut = Join-Path $logDir 'frontend.out.log'
    $frontendErr = Join-Path $logDir 'frontend.err.log'
    Start-Process -FilePath 'cmd.exe' `
        -ArgumentList @('/c', 'npm run dev -- --host 127.0.0.1') `
        -WorkingDirectory $frontendDir -WindowStyle Hidden `
        -RedirectStandardOutput $frontendOut -RedirectStandardError $frontendErr | Out-Null
    if (-not (Wait-Port 8089 60)) {
        Write-Host '前端启动失败，最近错误日志：' -ForegroundColor Red
        if (Test-Path -LiteralPath $frontendErr) {
            Get-Content -LiteralPath $frontendErr -Tail 20 | Write-Host
        }
        throw '前端 8089 未启动成功。'
    }
    Write-Host '前端 8089 已就绪' -ForegroundColor Green
}

# 最终检查
$failed = @()
foreach ($port in @(3306, 6379, 7687, 8001, 8089)) {
    if (-not (Test-Port $port)) { $failed += $port }
}
if ($failed.Count -gt 0) {
    Write-Host ("以下端口未就绪：" + ($failed -join ', ')) -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host '全部就绪：' -ForegroundColor Green
Write-Host '  前端       http://localhost:8089'
Write-Host '  聊天       http://localhost:8089/chat'
Write-Host '  数据看板   http://localhost:8089/dashboard'
Write-Host '  遗产查询与管理 http://localhost:8089/data  （输入管理员密码后解锁增删改查）'
Write-Host '  Swagger    http://localhost:8001/docs'
Write-Host '  Neo4j      http://localhost:7474/browser/  （数据库选 heritage）'
Write-Host ''
Write-Host '登录请使用已登记的邮箱；默认 demo@example.com 只是占位。' -ForegroundColor DarkGray
Write-Host '管理员密码在 backend\.env 的 ADMIN_PASSWORD。' -ForegroundColor DarkGray

if (-not $NoBrowser) {
    Start-Process 'http://localhost:8089' | Out-Null
}
