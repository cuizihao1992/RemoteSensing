# -*- coding: utf-8 -*-
import os
import requests
import logging
import subprocess
from concurrent.futures import ThreadPoolExecutor, wait, ALL_COMPLETED
from tqdm import tqdm
from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_remove_file, safe_make_dir
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
from SatelliteDataUtils.Downloader.BaseDataDownloader import BaseDataDownloader


class GaoFenDataDownloader(BaseDataDownloader):
    def __init__(self, gf_http_download_file, download_method="default", download_path="./", max_workers=2,
                 log_filename='debug.log', enable_logging=True, log_level=logging.INFO,
                 proxies=None, conn=None, check_filename=True,
                 filename_filter=None, quick_look=False, enable_processbar=True):
        super(GaoFenDataDownloader, self).__init__(base_url=None, username=None, password=None,
                                                   download_path=download_path, max_workers=max_workers,
                                                   log_filename=log_filename,
                                                   enable_logging=enable_logging,
                                                   log_level=log_level,
                                                   proxies=proxies, conn=conn, check_filename=check_filename,
                                                   filename_filter=filename_filter, quick_look=quick_look,
                                                   enable_processbar=enable_processbar)
        self.gf_http_download_file = gf_http_download_file
        self.download_method = download_method
        self.support_range = True
        self.rm_pack_archive = False
        self.time_sleep = False
        self.fetch_scene_from_file()

    def check_data_scene_exist(self, image_identification):
        return False

    def search_scene(self):
        pass  # 此方法在此类中不需要实现

    def authenticate(self):
        pass  # 此方法在此类中不需要实现

    def fetch_scene_from_file(self):
        if not os.path.isfile(self.gf_http_download_file):
            self.handle_error(f"File not found: {self.gf_http_download_file}")
            return None
        else:
            with open(self.gf_http_download_file, "r") as f:
                self.scenes_download = f.readlines()
            self.log_progress(f"Read {len(self.scenes_download)} scenes from file: {self.gf_http_download_file}")

    def download_data_stream(self, url, destination, filename=None, bar_position=0, decompress=True, max_retries=5):
        try:
            if destination is None:
                self.handle_error(f"TypeError: destination is None.")
                return None, None
            _, filename = super().download_data_stream(url, destination, filename, bar_position, decompress,
                                                       max_retries=max_retries)
            if filename is None:  # 下载失败
                self.log_warning(f"Download failed: {url}")
                return destination, None
            elif os.path.isdir(os.path.join(destination, filename)):  # 是一个目录
                self.log_progress(f"File already exists and extracted: {filename}")
            else:
                return destination, filename
        except FileNotFoundError as e:
            self.handle_error(f"File or directory not found: {str(e)}")
        except PermissionError as e:
            self.handle_error(f"Permission error: {str(e)}")
        except Exception as e:
            self.handle_error(f"An unexpected error occurred: {str(e)}")

    def download_data_multi_thread(self, decompress=True, max_retries=5):
        try:
            destinations = self.download_path
            if isinstance(destinations, list):
                if len(destinations) != len(self.scenes_download):
                    self.handle_error("Length mismatch between the scene list and the download path list.")
                for dest in destinations:
                    if not os.path.exists(dest):
                        safe_make_dir(dest)
            # 多线程下载方法
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                if isinstance(destinations, str):
                    if not os.path.exists(destinations):
                        safe_make_dir(destinations)
                    futures = [executor.submit(self.download_data_stream, url, destinations,
                                               url.split('/')[-1], index, decompress, max_retries)
                               for index, url in enumerate(self.scenes_download)]
                else:
                    futures = [executor.submit(self.download_data_stream, url, dest,
                                               url.split('/')[-1], index, decompress, max_retries)
                               for index, (url, dest) in enumerate(zip(self.scenes_download, destinations))]
                # 等待所有任务完成
                wait(futures, return_when=ALL_COMPLETED)
        except Exception as e:
            self.handle_error(f"Multi-threaded download error: {str(e)}")


# 使用示例
if __name__ == "__main__":
    downloader = GaoFenDataDownloader('gf_download_test.txt', 'wget')
    downloader.download_data_multi_thread()
