#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys
import os

print("=== Python环境信息 ===")
print(f"Python版本: {sys.version}")
print(f"当前工作目录: {os.getcwd()}")
print(f"Python路径:")
for i, path in enumerate(sys.path):
    print(f"  {i}: {path}")

print("\n=== 测试模块导入 ===")

try:
    from SatelliteDataUtils.Downloader.BaseDataDownloader import BaseDataDownloader
    print("✓ BaseDataDownloader 导入成功")
except ImportError as e:
    print(f"✗ BaseDataDownloader 导入失败: {e}")

try:
    from tqdm import tqdm
    print("✓ tqdm 导入成功")
except ImportError as e:
    print(f"✗ tqdm 导入失败: {e}")

try:
    import geopandas as gpd
    print("✓ geopandas 导入成功")
except ImportError as e:
    print(f"✗ geopandas 导入失败: {e}")

print("\n=== 解决方案建议 ===")
print("1. 确保在项目根目录运行")
print("2. 激活虚拟环境: .venv\\Scripts\\Activate.ps1")
print("3. 安装依赖: pip install -r SatelliteDataUtils/requirements.txt")
print("4. 使用模块方式运行: python -m SatelliteDataUtils.Downloader.SentinelDataDownloader") 