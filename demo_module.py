#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
演示 -m 参数的区别
"""

import sys
import os

def show_info():
    print("=== 当前环境信息 ===")
    print(f"当前工作目录: {os.getcwd()}")
    print(f"Python路径:")
    for i, path in enumerate(sys.path):
        print(f"  {i}: {path}")
    
    print(f"\n当前文件: {__file__}")
    print(f"模块名: {__name__}")
    
    # 测试导入
    try:
        from SatelliteDataUtils.Downloader.BaseDataDownloader import BaseDataDownloader
        print("✓ SatelliteDataUtils 导入成功")
    except ImportError as e:
        print(f"✗ SatelliteDataUtils 导入失败: {e}")

if __name__ == "__main__":
    show_info() 