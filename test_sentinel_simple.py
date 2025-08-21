#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
SentinelDataDownloader 综合测试脚本
用于测试所有主要功能模块
"""

import sys
import os

# 添加当前目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

def test_dependencies():
    """测试所有依赖包"""
    print("=== 测试依赖包 ===")
    
    dependencies = [
        ('numpy', 'numpy'),
        ('pandas', 'pandas'),
        ('geopandas', 'geopandas'),
        ('pyproj', 'pyproj'),
        ('pyogrio', 'pyogrio'),
        ('requests', 'requests'),
        ('tqdm', 'tqdm'),
        ('openpyxl', 'openpyxl')
    ]
    
    all_good = True
    for name, module in dependencies:
        try:
            imported_module = __import__(module)
            version = getattr(imported_module, '__version__', 'unknown')
            print(f"   ✅ {name}: {version}")
        except Exception as e:
            print(f"   ❌ {name}: {e}")
            all_good = False
    
    return all_good

def test_shapefile_reading():
    """测试shapefile读取"""
    print("\n=== 测试shapefile读取 ===")
    
    try:
        from SatelliteDataUtils.Downloader.SentinelDataDownloader import shp_coordinates
        
        # 测试坐标提取
        coordinates = shp_coordinates('SatelliteDataUtils/resource/s2_shandong.shp')
        print(f"✅ Shapefile读取成功")
        print(f"   坐标数量: {len(coordinates)}")
        print(f"   前3个坐标: {coordinates[:3]}")
        return True
    except Exception as e:
        print(f"❌ Shapefile读取失败: {e}")
        return False

def test_sentinel_initialization():
    """测试Sentinel初始化（不进行网络请求）"""
    print("\n=== 测试Sentinel初始化 ===")
    
    try:
        from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader
        
        # 创建实例但不进行身份验证
        downloader = SentinelDataDownloader(
            username="test@example.com",
            password="test123",
            download_path="./test_downloads",
            enable_logging=False
        )
        
        print("✅ SentinelDataDownloader 初始化成功")
        print(f"   数据集: {downloader.collections[:3]}...")
        print(f"   区域类型: {downloader.area_types}")
        return True
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        return False

def test_date_formatting():
    """测试日期格式化"""
    print("\n=== 测试日期格式化 ===")
    
    try:
        from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader
        
        downloader = SentinelDataDownloader(
            username="test@example.com",
            password="test123",
            download_path="./test_downloads",
            enable_logging=False
        )
        
        test_cases = [
            "2022-07-28",
            "2022-07-28 10:30:00",
            "2022-12-31"
        ]
        
        for date_str in test_cases:
            formatted = downloader.date_format(date_str)
            print(f"   ✅ {date_str} -> {formatted}")
        
        return True
    except Exception as e:
        print(f"❌ 日期格式化失败: {e}")
        return False

def test_file_structure():
    """测试文件结构"""
    print("\n=== 测试文件结构 ===")
    
    # 检查必要的文件
    required_files = [
        "SatelliteDataUtils/Downloader/SentinelDataDownloader.py",
        "SatelliteDataUtils/Downloader/BaseDataDownloader.py",
        "SatelliteDataUtils/FileHandler/BaseFileHandler.py",
        "SatelliteDataUtils/resource/s2_shandong.shp"
    ]
    
    all_exist = True
    for file_path in required_files:
        if os.path.exists(file_path):
            print(f"✅ {file_path}")
        else:
            print(f"❌ {file_path} (不存在)")
            all_exist = False
    
    return all_exist

def test_environment():
    """测试环境配置"""
    print("\n=== 测试环境配置 ===")
    
    import sys
    import os
    
    print(f"   Python版本: {sys.version}")
    print(f"   当前工作目录: {os.getcwd()}")
    print(f"   Python路径: {sys.executable}")
    
    # 检查虚拟环境
    if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("   ✅ 虚拟环境已激活")
        return True
    else:
        print("   ⚠️ 未检测到虚拟环境")
        return False

def main():
    """主函数"""
    print("🚀 SentinelDataDownloader 综合测试")
    print("=" * 60)
    
    # 1. 测试环境配置
    env_ok = test_environment()
    
    # 2. 测试依赖包
    deps_ok = test_dependencies()
    
    # 3. 测试文件结构
    files_ok = test_file_structure()
    
    # 4. 测试shapefile读取
    shp_ok = test_shapefile_reading()
    
    # 5. 测试初始化
    init_ok = test_sentinel_initialization()
    
    # 6. 测试日期格式化
    date_ok = test_date_formatting()
    
    print("\n" + "=" * 60)
    print("📊 测试结果:")
    print(f"   环境配置: {'✅' if env_ok else '⚠️'}")
    print(f"   依赖包: {'✅' if deps_ok else '❌'}")
    print(f"   文件结构: {'✅' if files_ok else '❌'}")
    print(f"   Shapefile: {'✅' if shp_ok else '❌'}")
    print(f"   初始化: {'✅' if init_ok else '❌'}")
    print(f"   日期格式化: {'✅' if date_ok else '❌'}")
    
    if all([deps_ok, files_ok, shp_ok, init_ok, date_ok]):
        print("\n🎉 所有测试通过！SentinelDataDownloader 可以正常使用。")
        print("\n💡 下一步:")
        print("1. 使用真实凭据进行身份验证")
        print("2. 运行完整的数据下载流程")
        print("3. 查看日志文件: log/debug.log")
        print("4. 使用模块方式运行: python -m SatelliteDataUtils.Downloader.SentinelDataDownloader")
    else:
        print("\n⚠️ 部分测试失败，请检查相关配置。")
        print("\n🔧 常见解决方案:")
        print("1. 激活虚拟环境: .venv\\Scripts\\Activate.ps1")
        print("2. 安装依赖包: pip install numpy pandas shapely pyproj pyogrio geopandas")
        print("3. 配置代理: pip config set global.proxy 'http://127.0.0.1:7890'")

if __name__ == "__main__":
    main() 