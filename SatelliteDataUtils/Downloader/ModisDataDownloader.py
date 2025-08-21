# -*- coding: utf-8 -*-
import logging
import time
from datetime import datetime
import os
import shutil
import numpy as np
from tqdm import tqdm
import requests
import re
import geopandas as gpd

# Earth Access for MODIS data
import earthaccess

from SatelliteDataUtils.Downloader.BaseDataDownloader import BaseDataDownloader
from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_make_dir
from concurrent.futures import ThreadPoolExecutor


class MODISDataDownloader(BaseDataDownloader):
    def __init__(self, username=None, password=None, download_path="./", enable_logging=False, 
                 log_filename="modis_debug.log", log_level=logging.INFO, max_workers=5, 
                 proxies=None, check_filename=True, filename_filter=None, quick_look=False, 
                 enable_processbar=True, cache_dir=None):
        """
        MODIS数据下载器
        :param username: NASA Earthdata用户名
        :param password: NASA Earthdata密码
        :param download_path: 下载路径
        :param enable_logging: 是否启用日志
        :param log_filename: 日志文件名
        :param log_level: 日志级别
        :param max_workers: 最大工作线程数
        :param proxies: 代理配置
        :param check_filename: 是否检查文件名
        :param filename_filter: 文件名过滤器
        :param quick_look: 是否下载快速查看图像
        :param enable_processbar: 是否启用进度条
        :param cache_dir: 缓存目录
        """
        self.dataset_name = None
        self.spatial_filter = None
        self.temporal_filter = None
        self.collections = [
            "MOD09A1", "MOD09GA", "MOD09GQ", "MOD09Q1", "MOD11A1", "MOD11A2", 
            "MOD13A1", "MOD13A2", "MOD13Q1", "MOD14A1", "MOD14A2", "MOD15A2H",
            "MOD16A2", "MOD17A2H", "MOD21A1D", "MOD21A1N", "MOD21A2", "MOD44B",
            "MCD12Q1", "MCD15A2H", "MCD19A1", "MCD19A2", "MCD43A1", "MCD43A2",
            "MCD43A3", "MCD43A4", "MCD64A1", "MYD09A1", "MYD09GA", "MYD09GQ",
            "MYD09Q1", "MYD11A1", "MYD11A2", "MYD13A1", "MYD13A2", "MYD13Q1",
            "MYD14A1", "MYD14A2", "MYD15A2H", "MYD16A2", "MYD17A2H", "MYD21A1D",
            "MYD21A1N", "MYD21A2", "MYD44B"
        ]
        self.area_types = ['polygon', 'point', 'bounding_box']
        self.scenes_count = None
        self.cache_dir = cache_dir
        self.download_scene_info = []
        self.granules = []
        
        # 设置代理环境变量
        if proxies:
            if 'http' in proxies:
                os.environ['http_proxy'] = proxies['http']
            if 'https' in proxies:
                os.environ['https_proxy'] = proxies['https']
        
        # 初始化基类
        super(MODISDataDownloader, self).__init__(
            base_url="https://cmr.earthdata.nasa.gov/search/granules.umm_json",
            username=username,
            password=password,
            download_path=download_path,
            log_filename=log_filename,
            enable_logging=enable_logging, 
            log_level=log_level,
            max_workers=max_workers, 
            proxies=proxies,
            check_filename=check_filename,
            filename_filter=filename_filter,
            quick_look=quick_look,
            enable_processbar=enable_processbar
        )
        
        # 初始化Earth Access
        self.authenticate()

    def authenticate(self):
        """
        身份验证 - 使用Earth Access登录
        :return: 'success' or None
        """
        try:
            if self.username and self.password:
                # 使用用户名密码登录
                earthaccess.login(strategy="interactive", persist=True)
                self.log_progress("Authentication successful using interactive login.")
            else:
                # 使用环境变量或配置文件登录
                earthaccess.login(persist=True)
                self.log_progress("Authentication successful using stored credentials.")
            return 'success'
        except Exception as e:
            self.handle_error(f"Authentication failed: {str(e)}")
            return None

    def date_format(self, date_str):
        """
        将日期字符串转换为标准格式 'YYYY-MM-DD'
        :param date_str: 日期字符串
        :return: 标准格式的日期字符串
        """
        try:
            # 尝试解析日期字符串
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            # 返回标准格式
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            try:
                # 尝试解析带有时间的日期字符串
                dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
                # 返回日期部分
                return dt.strftime('%Y-%m-%d')
            except ValueError:
                # 如果无法解析，抛出错误
                self.handle_error('Invalid date format. Supported formats: YYYY-MM-DD, YYYY-MM-DD HH:MM:SS')

    def search_scene(self, short_name=None, start_date=None, end_date=None, 
                    bounding_box=None, temporal=None, count=1000, version=None,
                    cloud_cover_min=None, cloud_cover_max=None, 
                    day_night_flag=None, collection_concept_id=None):
        """
        搜索MODIS场景
        :param short_name: 数据集短名称，如'MOD13A1'
        :param start_date: 开始日期，格式'YYYY-MM-DD'
        :param end_date: 结束日期，格式'YYYY-MM-DD'
        :param bounding_box: 边界框 [min_lon, min_lat, max_lon, max_lat]
        :param temporal: 时间范围，格式("YYYY-MM", "YYYY-MM")
        :param count: 最大结果数量
        :param version: 数据版本
        :param cloud_cover_min: 最小云量覆盖
        :param cloud_cover_max: 最大云量覆盖
        :param day_night_flag: 昼夜标志
        :param collection_concept_id: 集合概念ID
        :return: 搜索结果列表
        """
        self.scenes_download = []
        self.download_scene_info = []
        self.granules = []
        
        try:
            # 构建搜索参数
            search_params = {}
            
            if short_name:
                if short_name not in self.collections:
                    self.log_warning(f"Dataset {short_name} not in standard collections list. Proceeding anyway.")
                search_params['short_name'] = short_name
            
            if version:
                search_params['version'] = version
            
            if bounding_box:
                if len(bounding_box) != 4:
                    self.handle_error("Bounding box must have 4 elements: [min_lon, min_lat, max_lon, max_lat]")
                search_params['bounding_box'] = bounding_box
            
            if temporal:
                if isinstance(temporal, tuple) and len(temporal) == 2:
                    search_params['temporal'] = temporal
                else:
                    self.handle_error("Temporal must be a tuple of two dates: (start_date, end_date)")
            elif start_date and end_date:
                start_fmt = self.date_format(start_date)
                end_fmt = self.date_format(end_date)
                search_params['temporal'] = (start_fmt, end_fmt)
            
            if count:
                search_params['count'] = count
            
            # 执行搜索
            self.log_progress(f"Searching MODIS data with parameters: {search_params}")
            self.granules = earthaccess.search_data(**search_params)
            
            if not self.granules:
                self.log_warning("No granules found matching the search criteria.")
                return None
            
            self.scenes_count = len(self.granules)
            self.log_progress(f"Found {self.scenes_count} granules.")
            
            # 提取下载链接
            for granule in self.granules:
                try:
                    # 获取数据链接
                    data_links = granule.data_links()
                    if data_links:
                        # 通常第一个链接是主要数据文件
                        download_url = data_links[0]
                        self.scenes_download.append(download_url)
                        
                        # 保存场景信息
                        scene_info = {
                            'id': granule.id,
                            'title': granule.title,
                            'url': download_url,
                            'size': getattr(granule, 'size', 'Unknown'),
                            'date': getattr(granule, 'date', 'Unknown')
                        }
                        self.download_scene_info.append(scene_info)
                        
                        self.log_progress(f"Found download URL: {download_url}")
                    else:
                        self.log_warning(f"No data links found for granule: {granule.id}")
                        
                except Exception as e:
                    self.log_warning(f"Error processing granule {granule.id}: {str(e)}")
                    continue
            
            return self.download_scene_info
            
        except Exception as e:
            self.handle_error(f"Error during MODIS search: {str(e)}")
            return None

    def download_data_stream(self, url, destination, filename=None, bar_position=0, decompress=True, max_retries=5):
        """
        下载单个数据流
        :param url: 下载URL
        :param destination: 目标目录
        :param filename: 文件名
        :param bar_position: 进度条位置
        :param decompress: 是否解压缩
        :param max_retries: 最大重试次数
        :return: (destination, filename)
        """
        try:
            if destination is None:
                self.handle_error("TypeError: destination is None.")
                return None, None
            
            # 确保目标目录存在
            safe_make_dir(destination)
            
            # 如果没有指定文件名，从URL中提取
            if filename is None:
                filename = url.split('/')[-1]
            
            filepath = os.path.join(destination, filename)
            
            # 检查文件是否已存在
            if os.path.exists(filepath):
                self.log_progress(f"File already exists: {filepath}")
                return destination, filename
            
            # 下载文件
            self.log_progress(f"Downloading: {url}")
            
            response = requests.get(url, stream=True, proxies=self.proxies)
            response.raise_for_status()
            
            # 获取文件大小
            total_size = int(response.headers.get("content-length", 0))
            block_size = 1024
            
            # 创建进度条
            if self.enable_processbar:
                progress_bar = tqdm(
                    total=total_size, 
                    unit="B", 
                    unit_scale=True, 
                    desc=f"Downloading {filename}",
                    position=bar_position
                )
            else:
                progress_bar = None
            
            # 写入文件
            with open(filepath, "wb") as file:
                for data in response.iter_content(block_size):
                    file.write(data)
                    if progress_bar:
                        progress_bar.update(len(data))
            
            if progress_bar:
                progress_bar.close()
            
            # 验证下载
            if total_size != 0 and os.path.getsize(filepath) != total_size:
                raise RuntimeError("Downloaded file size does not match expected size")
            
            self.log_progress(f"Successfully downloaded: {filepath}")
            
            # 处理解压缩
            if decompress and self.is_compressed_file(filepath):
                self.handle_pack_archive(destination, filename)
                # 获取解压后的文件名
                file_basename, _ = os.path.splitext(filename)
                filename = file_basename
            
            return destination, filename
            
        except Exception as e:
            self.handle_error(f"Error downloading {url}: {str(e)}")
            return destination, None

    def download_data_multi_thread(self, decompress=True, max_retries=5):
        """
        多线程下载数据
        :param decompress: 是否解压缩
        :param max_retries: 最大重试次数
        :return: 下载结果列表
        """
        if not self.scenes_download:
            self.log_warning("No scenes to download. Please run search_scene() first.")
            return []
        
        results = []
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = []
            
            for index, url in enumerate(self.scenes_download):
                future = executor.submit(
                    self.download_data_stream, 
                    url, 
                    self.download_path, 
                    None, 
                    index, 
                    decompress, 
                    max_retries
                )
                futures.append(future)
            
            # 等待所有下载完成
            if self.enable_processbar:
                for future in tqdm(futures, desc="Downloading scenes"):
                    result = future.result()
                    results.append(result)
            else:
                for future in futures:
                    result = future.result()
                    results.append(result)
        
        return results

    def download_using_earthaccess(self, destination=None, threads=4):
        """
        使用Earth Access直接下载
        :param destination: 目标目录
        :param threads: 线程数
        :return: 下载结果
        """
        if not self.granules:
            self.log_warning("No granules to download. Please run search_scene() first.")
            return None
        
        if destination is None:
            destination = self.download_path
        
        try:
            self.log_progress(f"Downloading {len(self.granules)} granules to {destination}")
            result = earthaccess.download(self.granules, destination, threads=threads)
            self.log_progress("Download completed successfully.")
            return result
        except Exception as e:
            self.handle_error(f"Error during Earth Access download: {str(e)}")
            return None

    def search_and_download(self, short_name, start_date, end_date, bounding_box=None, 
                           destination=None, use_earthaccess=True, threads=4, decompress=True):
        """
        搜索并下载MODIS数据
        :param short_name: 数据集短名称
        :param start_date: 开始日期
        :param end_date: 结束日期
        :param bounding_box: 边界框
        :param destination: 目标目录
        :param use_earthaccess: 是否使用Earth Access下载
        :param threads: 线程数
        :param decompress: 是否解压缩
        :return: 下载结果
        """
        # 搜索场景
        search_result = self.search_scene(
            short_name=short_name,
            start_date=start_date,
            end_date=end_date,
            bounding_box=bounding_box
        )
        
        if not search_result:
            return None
        
        # 设置下载目录
        if destination:
            self.download_path = destination
        
        # 下载数据
        if use_earthaccess:
            return self.download_using_earthaccess(destination, threads)
        else:
            return self.download_data_multi_thread(decompress)

    def check_data_scene_exist(self, image_identification):
        """
        检查数据库中是否存在指定标识的数据场景
        :param image_identification: 图像标识
        :return: True or False
        """
        # 对于MODIS数据，可以检查文件是否已存在
        if not isinstance(image_identification, str):
            return False
        
        # 检查下载目录中是否存在该文件
        for filename in os.listdir(self.download_path):
            if image_identification in filename:
                return True
        
        return False


def shp_coordinates(input_shp):
    """
    从shapefile中提取坐标
    :param input_shp: shapefile路径
    :return: 坐标列表
    """
    df = gpd.read_file(input_shp)
    geom = df['geometry'][0]
    return list(geom.exterior.coords)


if __name__ == "__main__":
    # 配置参数
    username = "your_username"  # NASA Earthdata用户名
    password = "your_password"  # NASA Earthdata密码
    
    # 下载参数
    short_name = "MOD13A1"  # 植被指数数据
    start_date = "2022-08-12"
    end_date = "2022-08-29"
    
    # 山东省边界框 [min_lon, min_lat, max_lon, max_lat]
    bounding_box = [114.5, 34.5, 122.5, 38.5]
    
    # 输出目录
    out_dir = r'D:\Rsdata\MODIS\2022-08'
    os.makedirs(out_dir, exist_ok=True)
    
    # 创建下载器实例
    modis_downloader = MODISDataDownloader(
        username=username,
        password=password,
        download_path=out_dir,
        enable_processbar=True,
        enable_logging=True,
        log_level=logging.INFO,
        max_workers=4,
        proxies=None
    )
    
    # 搜索并下载数据
    result = modis_downloader.search_and_download(
        short_name=short_name,
        start_date=start_date,
        end_date=end_date,
        bounding_box=bounding_box,
        destination=out_dir,
        use_earthaccess=True,  # 使用Earth Access下载
        threads=4,
        decompress=False  # 不解压缩
    )
    
    if result:
        print(f"Download completed successfully. Files saved to: {out_dir}")
    else:
        print("Download failed or no data found.")
