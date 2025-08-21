# 安全批量删除脚本
# 使用方法: .\cleanup.ps1

param(
    [string]$Pattern = "",
    [switch]$Preview,
    [switch]$Force,
    [switch]$Backup
)

function Show-Help {
    Write-Host "Safe Batch Delete Tool" -ForegroundColor Green
    Write-Host "=" * 50
    Write-Host ""
    Write-Host "使用方法:" -ForegroundColor Yellow
    Write-Host "  .\cleanup.ps1 -Pattern '*.tmp' -Preview    # 预览要删除的文件"
    Write-Host "  .\cleanup.ps1 -Pattern '*.tmp' -Backup     # 备份后删除"
    Write-Host "  .\cleanup.ps1 -Pattern '*.tmp' -Force      # 强制删除（不备份）"
    Write-Host ""
    Write-Host "常用模式:" -ForegroundColor Yellow
    Write-Host "  '__pycache__'     # Python缓存目录"
    Write-Host "  '*.pyc'           # Python编译文件"
    Write-Host "  '._*'             # macOS元数据文件"
    Write-Host "  '.DS_Store'       # macOS系统文件"
    Write-Host "  '*.log'           # 日志文件"
    Write-Host "  '*.tmp'           # 临时文件"
    Write-Host ""
}

function Find-Files {
    param([string]$Pattern)
    
    Write-Host "🔍 搜索模式: $Pattern" -ForegroundColor Cyan
    
    $files = Get-ChildItem -Recurse -Name $Pattern -ErrorAction SilentlyContinue
    
    if ($files) {
        Write-Host "📁 找到 $($files.Count) 个文件:" -ForegroundColor Green
        $files | Select-Object -First 20 | ForEach-Object { Write-Host "  $_" }
        
        if ($files.Count -gt 20) {
            Write-Host "  ... 还有 $($files.Count - 20) 个文件" -ForegroundColor Gray
        }
    } else {
        Write-Host "❌ 没有找到匹配的文件" -ForegroundColor Red
    }
    
    return $files
}

function Backup-Files {
    param([array]$Files)
    
    if (-not $Files -or $Files.Count -eq 0) {
        return $null
    }
    
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupDir = "backup_$timestamp"
    
    Write-Host "💾 备份文件到: $backupDir" -ForegroundColor Yellow
    
    try {
        New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
        
        $backupCount = 0
        foreach ($file in $Files) {
            if (Test-Path $file) {
                $backupPath = Join-Path $backupDir $file
                $backupDirPath = Split-Path $backupPath -Parent
                
                if (-not (Test-Path $backupDirPath)) {
                    New-Item -ItemType Directory -Path $backupDirPath -Force | Out-Null
                }
                
                Copy-Item $file $backupPath -Force
                $backupCount++
            }
        }
        
        Write-Host "Backup completed: $backupCount files" -ForegroundColor Green
        return $backupDir
    } catch {
        Write-Host "❌ 备份失败: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Remove-FilesSafely {
    param([array]$Files, [bool]$Confirm = $true, [bool]$Backup = $true)
    
    if (-not $Files -or $Files.Count -eq 0) {
        Write-Host "❌ 没有文件需要删除" -ForegroundColor Red
        return
    }
    
    Write-Host "🗑️  准备删除 $($Files.Count) 个文件" -ForegroundColor Yellow
    
    # 备份
    if ($Backup) {
        $backupDir = Backup-Files -Files $Files
        if (-not $backupDir) {
            Write-Host "❌ 备份失败，取消删除" -ForegroundColor Red
            return
        }
    }
    
    # 确认删除
    if ($Confirm) {
        $response = Read-Host "⚠️  确认删除 $($Files.Count) 个文件吗？(y/N)"
        if ($response -ne 'y' -and $response -ne 'Y') {
            Write-Host "❌ 取消删除" -ForegroundColor Red
            return
        }
    }
    
    # 执行删除
    $deletedCount = 0
    foreach ($file in $Files) {
        try {
            if (Test-Path $file) {
                Remove-Item $file -Force
                $deletedCount++
                Write-Host "  ✓ 删除: $file" -ForegroundColor Green
            }
        } catch {
            Write-Host "  ❌ 删除失败: $file - $($_.Exception.Message)" -ForegroundColor Red
        }
    }
    
    Write-Host "✅ 删除完成: $deletedCount/$($Files.Count) 个文件" -ForegroundColor Green
}

# 主程序
if (-not $Pattern) {
    Show-Help
    exit
}

# 查找文件
$files = Find-Files -Pattern $Pattern

if (-not $files) {
    exit
}

# 预览模式
if ($Preview) {
    Write-Host "Preview mode, no deletion" -ForegroundColor Cyan
    exit
}

# 删除文件
$confirm = -not $Force
$backup = $Backup -or (-not $Force)
Remove-FilesSafely -Files $files -Confirm $confirm -Backup $backup 