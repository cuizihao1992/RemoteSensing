# 安全批量删除指南

## 🚨 重要提醒

**批量删除前请务必：**
1. ✅ 预览要删除的文件
2. ✅ 确认文件确实可以删除
3. ✅ 备份重要文件
4. ✅ 使用安全的删除工具

## 🛠️ 可用的删除工具

### 1. PowerShell 脚本 (推荐)
```powershell
# 查看帮助
.\cleanup_simple.ps1

# 预览要删除的文件
.\cleanup_simple.ps1 -Pattern "*.tmp" -Preview

# 安全删除（自动备份）
.\cleanup_simple.ps1 -Pattern "*.tmp"

# 强制删除（不备份）
.\cleanup_simple.ps1 -Pattern "*.tmp" -Force
```

### 2. Python 脚本
```bash
# 运行交互式清理工具
python safe_cleanup.py
```

## 📋 常用删除模式

### Python 相关
```powershell
# Python 缓存文件
.\cleanup_simple.ps1 -Pattern "*.pyc" -Preview
.\cleanup_simple.ps1 -Pattern "__pycache__" -Preview

# Python 编译文件
.\cleanup_simple.ps1 -Pattern "*.pyo" -Preview
.\cleanup_simple.ps1 -Pattern "*.pyd" -Preview
```

### macOS 相关
```powershell
# macOS 元数据文件
.\cleanup_simple.ps1 -Pattern "._*" -Preview
.\cleanup_simple.ps1 -Pattern ".DS_Store" -Preview
.\cleanup_simple.ps1 -Pattern ".AppleDouble" -Preview
```

### 日志和临时文件
```powershell
# 日志文件
.\cleanup_simple.ps1 -Pattern "*.log" -Preview

# 临时文件
.\cleanup_simple.ps1 -Pattern "*.tmp" -Preview
.\cleanup_simple.ps1 -Pattern "*.temp" -Preview
.\cleanup_simple.ps1 -Pattern "*.bak" -Preview
```

## 🔒 安全删除的最佳实践

### 1. 预览模式
```powershell
# 总是先预览
.\cleanup_simple.ps1 -Pattern "YOUR_PATTERN" -Preview
```

### 2. 备份重要文件
```powershell
# 脚本会自动创建备份
.\cleanup_simple.ps1 -Pattern "*.important"  # 自动备份
```

### 3. 分批删除
```powershell
# 不要一次性删除太多文件
.\cleanup_simple.ps1 -Pattern "*.log"        # 先删除日志
.\cleanup_simple.ps1 -Pattern "*.tmp"        # 再删除临时文件
```

### 4. 确认删除
```powershell
# 脚本会要求确认
.\cleanup_simple.ps1 -Pattern "*.old"
# 会提示: Confirm deletion of X files? (y/N)
```

## ⚠️ 危险操作警告

### 不要这样做：
```powershell
# ❌ 危险：删除所有文件
.\cleanup_simple.ps1 -Pattern "*" -Force

# ❌ 危险：删除系统文件
.\cleanup_simple.ps1 -Pattern "*.exe" -Force

# ❌ 危险：删除源代码
.\cleanup_simple.ps1 -Pattern "*.py" -Force
```

### 安全做法：
```powershell
# ✅ 安全：只删除特定类型
.\cleanup_simple.ps1 -Pattern "*.pyc" -Preview
.\cleanup_simple.ps1 -Pattern "*.log" -Preview

# ✅ 安全：先预览再删除
.\cleanup_simple.ps1 -Pattern "*.tmp" -Preview
.\cleanup_simple.ps1 -Pattern "*.tmp"
```

## 🔄 恢复删除的文件

如果误删了文件，可以从备份中恢复：

```powershell
# 查看备份目录
ls backup_*

# 恢复文件
Copy-Item "backup_20231201_143022\your_file.txt" ".\"
```

## 📊 删除统计

脚本会显示：
- 找到的文件数量
- 成功删除的文件数量
- 删除失败的文件及原因
- 备份位置

## 🎯 针对你的项目

对于你的遥感数据处理项目，建议删除：

```powershell
# 1. Python 缓存
.\cleanup_simple.ps1 -Pattern "*.pyc" -Preview
.\cleanup_simple.ps1 -Pattern "__pycache__" -Preview

# 2. 日志文件
.\cleanup_simple.ps1 -Pattern "*.log" -Preview

# 3. 临时文件
.\cleanup_simple.ps1 -Pattern "*.tmp" -Preview

# 4. 下载缓存（如果确定不需要）
.\cleanup_simple.ps1 -Pattern "cache\*" -Preview
```

## 🆘 紧急情况

如果误删了重要文件：

1. **立即停止** 任何删除操作
2. **检查备份目录** `backup_*`
3. **恢复文件** 从备份中复制
4. **检查回收站** Windows 回收站
5. **使用数据恢复软件** 如 Recuva

---

**记住：删除前预览，删除时备份，删除后确认！** 