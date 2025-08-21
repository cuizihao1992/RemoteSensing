# Simple Safe Batch Delete Script
param(
    [string]$Pattern = "",
    [switch]$Preview,
    [switch]$Force
)

function Show-Help {
    Write-Host "Safe Batch Delete Tool" -ForegroundColor Green
    Write-Host "====================="
    Write-Host ""
    Write-Host "Usage:" -ForegroundColor Yellow
    Write-Host "  .\cleanup_simple.ps1 -Pattern '*.tmp' -Preview    # Preview files"
    Write-Host "  .\cleanup_simple.ps1 -Pattern '*.tmp'             # Delete with backup"
    Write-Host "  .\cleanup_simple.ps1 -Pattern '*.tmp' -Force      # Force delete"
    Write-Host ""
    Write-Host "Common patterns:" -ForegroundColor Yellow
    Write-Host "  '__pycache__'     # Python cache directories"
    Write-Host "  '*.pyc'           # Python compiled files"
    Write-Host "  '._*'             # macOS metadata files"
    Write-Host "  '.DS_Store'       # macOS system files"
    Write-Host "  '*.log'           # Log files"
    Write-Host "  '*.tmp'           # Temporary files"
    Write-Host ""
}

function Find-Files {
    param([string]$Pattern)
    
    Write-Host "Searching for pattern: $Pattern" -ForegroundColor Cyan
    
    $files = Get-ChildItem -Recurse -Name $Pattern -ErrorAction SilentlyContinue
    
    if ($files) {
        Write-Host "Found $($files.Count) files:" -ForegroundColor Green
        $files | Select-Object -First 10 | ForEach-Object { Write-Host "  $_" }
        
        if ($files.Count -gt 10) {
            Write-Host "  ... and $($files.Count - 10) more files" -ForegroundColor Gray
        }
    } else {
        Write-Host "No files found matching pattern" -ForegroundColor Red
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
    
    Write-Host "Backing up files to: $backupDir" -ForegroundColor Yellow
    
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
        Write-Host "Backup failed: $($_.Exception.Message)" -ForegroundColor Red
        return $null
    }
}

function Remove-FilesSafely {
    param([array]$Files, [bool]$Confirm = $true, [bool]$Backup = $true)
    
    if (-not $Files -or $Files.Count -eq 0) {
        Write-Host "No files to delete" -ForegroundColor Red
        return
    }
    
    Write-Host "Preparing to delete $($Files.Count) files" -ForegroundColor Yellow
    
    # Backup
    if ($Backup) {
        $backupDir = Backup-Files -Files $Files
        if (-not $backupDir) {
            Write-Host "Backup failed, cancelling deletion" -ForegroundColor Red
            return
        }
    }
    
    # Confirm deletion
    if ($Confirm) {
        $response = Read-Host "Confirm deletion of $($Files.Count) files? (y/N)"
        if ($response -ne 'y' -and $response -ne 'Y') {
            Write-Host "Deletion cancelled" -ForegroundColor Red
            return
        }
    }
    
    # Execute deletion
    $deletedCount = 0
    foreach ($file in $Files) {
        try {
            if (Test-Path $file) {
                Remove-Item $file -Force
                $deletedCount++
                Write-Host "  Deleted: $file" -ForegroundColor Green
            }
        } catch {
            Write-Host "  Failed to delete: $file - $($_.Exception.Message)" -ForegroundColor Red
        }
    }
    
    Write-Host "Deletion completed: $deletedCount/$($Files.Count) files" -ForegroundColor Green
}

# Main program
if (-not $Pattern) {
    Show-Help
    exit
}

# Find files
$files = Find-Files -Pattern $Pattern

if (-not $files) {
    exit
}

# Preview mode
if ($Preview) {
    Write-Host "Preview mode - no deletion performed" -ForegroundColor Cyan
    exit
}

# Delete files
$confirm = -not $Force
$backup = -not $Force
Remove-FilesSafely -Files $files -Confirm $confirm -Backup $backup 