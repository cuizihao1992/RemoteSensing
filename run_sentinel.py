#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Sentinel数据下载器启动脚本
解决PyCharm和命令行运行差异问题
"""

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

def main():
    """主函数"""
    print("=== Sentinel数据下载器 ===")
    print("正在启动...")
    
    try:
        # 导入并运行Sentinel下载器
        from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader, shp_coordinates
        import numpy as np
        
        # 配置参数
        username = "gloryFading@protonmail.com"
        password = "7OnlyDayDream."
        
        date_range = np.arange(np.datetime64('2022-07-28'), np.datetime64('2022-12-31'), np.timedelta64(30, 'D'))
        date_range = np.insert(date_range, len(date_range), np.datetime64('2023-01-01'))
        
        out_dir = r'D:\Rsdata\Sentinel-2\L2A\2022-07-'
        os.makedirs(out_dir, exist_ok=True)
        
        # 读取shapefile坐标
        shp_path = os.path.join(project_root, 'SatelliteDataUtils', 'resource', 's2_shandong.shp')
        coordinates = shp_coordinates(shp_path)
        
        for i in range(len(date_range)-1):
            start_date = date_range[i].astype(str)
            end_date = date_range[i+1].astype(str)
            
            print(f"处理时间段: {start_date} 到 {end_date}")
            
            sentinel_downloader = SentinelDataDownloader(
                username=username,
                password=password,
                download_path="sentinel-2", 
                enable_processbar=True,
                enable_logging=True, 
                log_level=logging.INFO, 
                max_workers=4,
                proxies=None
            )
            
            sentinel_downloader.search_scene(
                start_date=start_date,
                end_date=end_date,
                area_type='polygon',
                coordinates=coordinates,
                collection='SENTINEL-2',
                query_name='L2A',
                orderby_option='ContentDate/Start',
                orderby_direction='asc'
            )
            
            urls = sentinel_downloader.scenes_download
            nImages = len(urls)
            print(f'找到 {nImages} 张图像')
            
            for idx, url in enumerate(urls):
                print(f'{idx+1} / {nImages}, {start_date} to {end_date}')
                sentinel_downloader.download_data_stream(url, out_dir)
                
    except ImportError as e:
        print(f"导入错误: {e}")
        print("请确保:")
        print("1. 已激活虚拟环境: .venv\\Scripts\\Activate.ps1")
        print("2. 已安装依赖: pip install -r SatelliteDataUtils/requirements.txt")
        print("3. 在项目根目录运行此脚本")
    except Exception as e:
        print(f"运行错误: {e}")

if __name__ == "__main__":
    main() 