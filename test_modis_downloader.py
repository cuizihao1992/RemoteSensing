# -*- coding: utf-8 -*-
"""
MODIS数据下载器测试脚本
测试新创建的MODISDataDownloader类的功能
"""

import os
import sys
import logging
from datetime import datetime

# 添加项目路径到sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from SatelliteDataUtils.Downloader.MODISDataDownloader import MODISDataDownloader


def test_modis_downloader():
    """测试MODIS下载器功能"""
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    print("=== MODIS数据下载器测试 ===")
    
    # 配置参数
    username = "your_username"  # 请替换为你的NASA Earthdata用户名
    password = "your_password"  # 请替换为你的NASA Earthdata密码
    
    # 测试参数
    short_name = "MOD13A1"  # 植被指数数据
    start_date = "2022-08-12"
    end_date = "2022-08-29"
    
    # 山东省边界框 [min_lon, min_lat, max_lon, max_lat]
    bounding_box = [114.5, 34.5, 122.5, 38.5]
    
    # 输出目录
    out_dir = r'D:\Rsdata\MODIS\test_2022-08'
    os.makedirs(out_dir, exist_ok=True)
    
    try:
        # 创建下载器实例
        print("1. 创建MODIS下载器实例...")
        modis_downloader = MODISDataDownloader(
            username=username,
            password=password,
            download_path=out_dir,
            enable_processbar=True,
            enable_logging=True,
            log_level=logging.INFO,
            max_workers=2,  # 减少线程数用于测试
            proxies=None
        )
        print("✓ 下载器实例创建成功")
        
        # 测试搜索功能
        print("\n2. 测试搜索功能...")
        search_result = modis_downloader.search_scene(
            short_name=short_name,
            start_date=start_date,
            end_date=end_date,
            bounding_box=bounding_box,
            count=5  # 限制结果数量用于测试
        )
        
        if search_result:
            print(f"✓ 搜索成功，找到 {len(search_result)} 个场景")
            for i, scene in enumerate(search_result[:3]):  # 只显示前3个
                print(f"  场景 {i+1}: {scene.get('title', 'Unknown')}")
        else:
            print("✗ 搜索失败或未找到数据")
            return False
        
        # 测试下载功能（仅下载1个文件用于测试）
        print("\n3. 测试下载功能...")
        if modis_downloader.scenes_download:
            # 只下载第一个文件进行测试
            test_url = modis_downloader.scenes_download[0]
            print(f"测试下载: {test_url}")
            
            result = modis_downloader.download_data_stream(
                url=test_url,
                destination=out_dir,
                decompress=False  # 不解压缩
            )
            
            if result and result[1]:
                print(f"✓ 下载成功: {result[1]}")
            else:
                print("✗ 下载失败")
                return False
        else:
            print("✗ 没有可下载的URL")
            return False
        
        print("\n=== 测试完成 ===")
        print(f"下载目录: {out_dir}")
        return True
        
    except Exception as e:
        print(f"✗ 测试过程中出现错误: {str(e)}")
        return False


def test_earthaccess_only():
    """仅测试Earth Access功能（不需要认证）"""
    
    print("=== Earth Access功能测试 ===")
    
    try:
        import earthaccess
        
        # 测试Earth Access登录
        print("1. 测试Earth Access登录...")
        earthaccess.login(persist=True)
        print("✓ Earth Access登录成功")
        
        # 测试搜索功能
        print("\n2. 测试搜索功能...")
        granules = earthaccess.search_data(
            short_name='MOD13A1',
            bounding_box=[114.5, 34.5, 122.5, 38.5],
            temporal=("2022-08", "2022-08"),
            count=3
        )
        
        if granules:
            print(f"✓ 搜索成功，找到 {len(granules)} 个granules")
            for i, granule in enumerate(granules):
                print(f"  Granule {i+1}: {granule.title}")
        else:
            print("✗ 搜索失败或未找到数据")
            return False
        
        print("\n=== Earth Access测试完成 ===")
        return True
        
    except Exception as e:
        print(f"✗ Earth Access测试失败: {str(e)}")
        return False


if __name__ == "__main__":
    print("选择测试模式:")
    print("1. 完整测试（需要NASA Earthdata账号）")
    print("2. 仅测试Earth Access功能")
    
    choice = input("请输入选择 (1 或 2): ").strip()
    
    if choice == "1":
        success = test_modis_downloader()
    elif choice == "2":
        success = test_earthaccess_only()
    else:
        print("无效选择，默认运行Earth Access测试")
        success = test_earthaccess_only()
    
    if success:
        print("\n🎉 测试成功完成！")
    else:
        print("\n❌ 测试失败，请检查错误信息") 