import json
import logging
import os
import time
import requests
from SatelliteDataUtils.Downloader.LandsatDataDownloader import LandsatDataDownloader
from base64 import b64encode
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_make_dir


# noinspection PyShadowingNames
class ModisDataDownloader(LandsatDataDownloader):
    """
    请使用NASA Earthdata登录凭据登录，从NASA LP DAAC集合下载数据。
    这些数据集需要登录NASA Earthdata和USGS EarthExplorer系统才能访问数据。
    Please sign in with NASA Earthdata Login Credentials to download data from the NASA LP DAAC Collections.
    These datasets require login on both NASA Earthdata and USGS EarthExplorer systems to access data.
    """

    def __init__(self, usgs_username, usgs_password, nasa_username, nasa_password,
                 download_path="./", enable_logging=False, log_filename="debug.log",
                 log_level=logging.INFO, max_workers=5, proxies=None, check_filename=True, filename_filter=None,
                 enable_processbar=True):
        self.nasa_username = nasa_username
        self.nasa_password = nasa_password
        super().__init__(username=usgs_username, password=usgs_password, download_path=download_path,
                         enable_logging=enable_logging,
                         log_filename=log_filename, log_level=log_level, max_workers=max_workers, proxies=proxies,
                         check_filename=check_filename, filename_filter=filename_filter,
                         enable_processbar=enable_processbar)
        self.time_sleep = False
        self.init_http_header()

    def init_http_header(self):
        user_pwd = "{us}:{pw}".format(us=self.nasa_username, pw=self.nasa_password)
        userAndPass = b64encode(str.encode(user_pwd)).decode("ascii")
        self.header = {'Authorization': 'Basic %s' % userAndPass}

    def check_data_scene_exist(self, image_identification):
        if not isinstance(image_identification, str):
            return False
        image_identification = image_identification.split(".hdf")[0]
        return super(LandsatDataDownloader, self).check_data_scene_exist(image_identification)

    def download_data_stream(self, url, destination, filename=None, bar_position=0, decompress=False, max_retries=5):
        if filename is None:
            filename = url.split("/")[-1]  # 获取文件名部分
        if filename.endswith('.xml'):  # xml文件链接不下载，后面下载hdf文件时会自动下载对应的xml文件
            return destination, None
        # 下载hdf文件时，同时下载对应的xml文件
        dirname = filename.split(".hdf")[0]
        dest = os.path.join(destination, dirname)
        if not os.path.exists(dest) or not os.path.isdir(dest):
            safe_make_dir(dest)
        xml_filename = filename + ".xml"
        _, res1 = super(LandsatDataDownloader, self).download_data_stream(url + ".xml", dest, xml_filename,
                                                                bar_position, False, max_retries)
        _, res2 = super(LandsatDataDownloader, self).download_data_stream(url, dest, filename,
                                                                bar_position, False, max_retries)
        if res1 is None and res2 is None:
            if not os.listdir(dest):
                os.rmdir(dest)
                return destination, None
        return destination, dirname


if __name__ == '__main__':
    # USGS EarthExplorer登录凭据 检索MODIS数据
    usgs_username = "MrYesterday"
    usgs_password = "NotARealPassword"
    # NASA Earthdata登录凭据 下载MODIS数据
    nasa_username = "2877215030@qq.com"
    nasa_password = "NotARealPassword"
    # proxy = {
    #     "http": "http://localhost:7897",
    #     "https": "http://localhost:7897"
    # }
    downloader = ModisDataDownloader(usgs_username=usgs_username, usgs_password=usgs_password,
                                     nasa_username=nasa_username, nasa_password=nasa_password,
                                     download_path="modis", enable_processbar=True,
                                     enable_logging=True, log_level=logging.INFO, max_workers=5, proxies=None)
    # 数据集搜索
    downloader.search_dataset(dataset_name="modis_mod13q1_v61", start_date='2020-01-01', end_date='2020-05-30',
                              spatial_filter_type='mbr', bbox=[0, 0, 30, 100], sort_field=None, sort_direction='asc')
    # 场景搜索
    # 注意，这里的日期检索start_date和end_date指定了一个区间，返回数据的日期区间一定会与这个区间有交集，但不会完全包含这个区间
    # 云量相关参数无效
    downloader.search_scene(start_date="2020-01-01", end_date="2020-01-31", spatial_filter_type='mbr',
                            bbox=[30, 120, 40, 130], cloud_min=0, cloud_max=100, unknown_cloud=True,
                            sort_direction='asc', sort_field=None,
                            starting_number=0, max_results=1)
    # 下载数据
    downloader.download_data_multi_thread()
