# SentinelDataDownloader 调试指南

## 📁 文件说明

### 保留的文件
- **`DEBUG_SUCCESS.md`** - 完整的调试成功指南，包含所有解决方案
- **`test_sentinel_simple.py`** - 综合测试脚本，用于验证所有功能
- **`debug_config.py`** - 调试配置文件，包含调试和生产环境配置
- **`SatelliteDataUtils/Downloader/SentinelDataDownloader.py`** - 主程序文件
- **`.vscode/launch.json`** - VS Code调试配置文件

### 已删除的文件
- `DEBUG_GUIDE.md` - 内容已合并到 DEBUG_SUCCESS.md
- `debug_without_numpy.py` - 功能已整合到 test_sentinel_simple.py
- `simple_debug.py` - 功能已整合到 test_sentinel_simple.py
- `PROXY_SETUP.md` - 内容已合并到 DEBUG_SUCCESS.md
- `debug_sentinel.py` - 空文件，已删除

## 🚀 快速开始

### 1. 运行测试
```bash
# 激活虚拟环境
.venv\Scripts\Activate.ps1

# 运行综合测试
python test_sentinel_simple.py
```

### 2. 运行主程序
```bash
# 模块方式运行（推荐）
python -m SatelliteDataUtils.Downloader.SentinelDataDownloader
```

### 3. 查看日志
```bash
# 实时查看日志
Get-Content "log\debug.log" -Wait -Tail 10
```

## 🔧 VS Code 调试配置

### 可用的调试配置
1. **Debug SentinelDataDownloader** - 直接调试主程序文件
2. **Debug SentinelDataDownloader (Module Mode)** - 模块方式调试
3. **Debug SentinelDataDownloader (Test Mode)** - 调试测试脚本

### 使用方法
1. 在VS Code中按 `F5` 或点击调试按钮
2. 选择相应的调试配置
3. 设置断点进行调试

### 调试配置特点
- ✅ 自动设置工作目录
- ✅ 自动配置Python路径
- ✅ 使用虚拟环境Python解释器
- ✅ 支持断点调试
- ✅ 支持变量查看

## 📋 调试状态

✅ **所有问题已解决**：
- 代理配置问题
- 依赖包安装问题
- Shapefile读取问题
- 模块导入问题

## 📖 详细文档

查看 `DEBUG_SUCCESS.md` 获取完整的调试指南和解决方案。

## 🎯 调试建议

### 1. 使用VS Code调试
- 在关键函数处设置断点
- 使用调试控制台查看变量
- 使用调用堆栈跟踪执行流程

### 2. 使用配置文件
- 修改 `debug_config.py` 中的配置
- 区分调试和生产环境配置
- 根据需要调整参数

### 3. 日志调试
- 查看 `log/debug.log` 文件
- 使用实时日志监控
- 分析错误信息

---

**🎉 调试完成！SentinelDataDownloader 现在可以正常使用了！** 