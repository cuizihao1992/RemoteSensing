# -*- coding: utf-8 -*-
import datetime
import os.path
import re
import time
from abc import ABC, abstractmethod
from shutil import unpack_archive, ReadError
from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_remove_file, safe_make_dir
import psycopg
import requests
import logging
from concurrent.futures import ThreadPoolExecutor, wait, ALL_COMPLETED
from tqdm import tqdm
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
import subprocess

class BaseDataDownloader(BaseLogger, ABC):
    def __init__(self, base_url, username, password, download_path="./", max_workers=5, log_filename=None,
                 enable_logging=False, log_level=logging.INFO, proxies=None, conn=None, check_filename=True,
                 filename_filter=None, quick_look=False, enable_processbar=True):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.download_path = download_path  # 下载的目标路径
        self.session = requests.Session()
        self.max_workers = max_workers
        self.proxies = proxies  # 代理配置
        self.scenes_download = []
        self.apikey = None
        self.header = None
        self.decompress_mkdir = True
        self.conn = conn
        self.check_filename = check_filename
        self.filename_filter = filename_filter
        self.quick_look = quick_look
        self.enable_processbar = enable_processbar
        self.max_retries = 3
        self.time_sleep = True  # 避免频繁请求导致连接失败
        self.support_range = False  # 是否支持断点续传
        self.chunk_size = 1024  # 默认1K
        self.download_method = 'requests'  # 下载方式参数，默认使用requests
        self.rm_pack_archive = True  # 是否删除压缩包
        super(BaseDataDownloader, self).__init__(log_filename, enable_logging, log_level)

    @staticmethod
    def is_compressed_file(file_path):
        compressed_extensions = ('.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz')
        return file_path.lower().endswith(compressed_extensions)

    @abstractmethod
    def check_data_scene_exist(self, image_identification):
        if self.conn is None or not image_identification:
            return False
        if not isinstance(image_identification, str):
            return False
        retries = 0
        while retries < self.max_retries:
            try:
                with self.conn.cursor() as cursor:
                    # noinspection SqlResolve
                    sql_query = "SELECT * FROM oge_image where image_identification = %s"
                    cursor.execute(sql_query, (image_identification,))
                    result = cursor.fetchone()
                    if result is not None:
                        return True
                    else:
                        return False
            except psycopg.OperationalError as e:
                # 捕获连接异常，重新连接数据库
                self.log_warning(f"OperationalError: {str(e)}. Reconnecting to the database...")
                self.conn.connect()  # 重新连接数据库
                retries += 1
            except Exception as e:
                self.handle_error(f"Error in check_data_scene: {str(e)}", False)
                retries += 1
        if retries >= self.max_retries:
            self.handle_error(f"Max retries reached. Failed to check data scene after {self.max_retries} attempts.")
        return False

    @staticmethod
    def is_valid_date_format(date_str):
        try:
            datetime.datetime.strptime(date_str, '%Y-%m-%d')
            return True
        except ValueError:
            return False

    def handle_redirect(self, url, header=None,):
        if header is None:
            response = self.session.get(url, stream=True, allow_redirects=False, proxies=self.proxies, timeout=30)
        else:
            response = self.session.get(url, stream=True, allow_redirects=False, proxies=self.proxies, headers=header, timeout=30)
        status_code = response.status_code
        while status_code in (301, 302, 303, 307):
            if header is None:
                response = self.session.get(url, stream=True, allow_redirects=False, proxies=self.proxies, timeout=30)
            else:
                response = self.session.get(url, stream=True, allow_redirects=False, proxies=self.proxies,
                                            headers=header, timeout=30)
            if 'Location' not in response.headers:
                break  # 已到达最终真实下载地址
            url = response.headers['Location']
            status_code = response.status_code
        return response

    @abstractmethod
    def search_scene(self):
        pass

    @abstractmethod
    def authenticate(self):
        pass

    def download_using_wget(self, url, destination, filename=None, silent=True):
        if filename is None:
            filename = url.split("/")[-1]
        filepath = os.path.join(destination, filename)
        if os.path.exists(filepath):
            self.log_progress(f"File {filename} already exists in {destination}. Skipping download.")
            return
        try:
            self.log_progress(f"Downloading {url} using wget.")
            wget_command = ["wget", url, "-O", filepath]
            if silent:
                wget_command.append("-q")
            result = subprocess.run(wget_command, check=True)
            self.log_progress(f"Downloaded {filename} to {destination} using wget.")
        except subprocess.CalledProcessError as e:
            self.log_warning(f"wget download failed: {e}.")
            raise

    def download_using_curl(self, url, destination, filename=None, silent=True):
        if filename is None:
            filename = url.split("/")[-1]
        filepath = os.path.join(destination, filename)
        if os.path.exists(filepath):
            self.log_progress(f"File {filename} already exists in {destination}. Skipping download.")
            return
        try:
            self.log_progress(f"Downloading {url} using curl.")
            curl_command = ["curl", "-o", filepath, url]
            if silent:
                curl_command.extend(["-s", "-S"])
            result = subprocess.run(curl_command, check=True)
            self.log_progress(f"Downloaded {filename} to {destination} using curl.")
        except subprocess.CalledProcessError as e:
            self.log_warning(f"curl download failed: {e}.")
            raise

    def handle_pack_archive(self, destination, filename):
        file_basename, _ = os.path.splitext(filename)
        file_dir = os.path.join(destination, file_basename)
        if not os.path.exists(file_dir):
            safe_make_dir(file_dir)
        unpack_archive(os.path.join(destination, filename), file_dir)
        self.log_progress(f"Decompressed {filename} successfully to {file_dir}")
        # 解压完成后删除源文件
        if self.rm_pack_archive:
            os.remove(os.path.join(destination, filename))

    def download_data_stream(self, url, destination, filename=None, bar_position=0, decompress=True, max_retries=5):
        retries = 0
        while retries < max_retries:
            try:
                if self.download_method.lower() == 'wget':
                    self.download_using_wget(url=url, destination=destination,
                                             filename=filename, silent=not self.enable_processbar)
                    if decompress and os.path.isfile(os.path.join(destination, filename)):
                        self.handle_pack_archive(destination, filename)
                    return destination, filename
                elif self.download_method.lower() == 'curl':
                    self.download_using_curl(url=url, destination=destination,
                                             filename=filename, silent=not self.enable_processbar)
                    if decompress and os.path.isfile(os.path.join(destination, filename)):
                        self.handle_pack_archive(destination, filename)
                    return destination, filename
                initial = 0
                content_size = 0
                if filename is not None:
                    if self.support_range:
                        # 断点续传
                        local_filename = os.path.join(destination, filename)
                        resume_header = {}
                        # 检查本地文件是否存在，获取已下载的文件大小
                        if os.path.exists(local_filename):
                            resume_header['Range'] = 'bytes=%d-' % os.path.getsize(local_filename)
                            if self.header is not None and isinstance(self.header, dict):
                                self.header.update(resume_header)
                            else:
                                self.header = resume_header
                            initial = int(os.path.getsize(local_filename))
                            content_size += initial
                    response = self.handle_redirect(url, self.header)
                    response.raise_for_status()
                else:  # filename 为空 不是断点重传
                    # 实现支持流传输的数据下载逻辑
                    response = self.handle_redirect(url, self.header)
                    response.raise_for_status()
                    content_disposition = None
                    if 'Content-Disposition' in response.headers:
                        content_disposition = response.headers['Content-Disposition']
                    if content_disposition is not None:
                        # 从Content-Disposition中提取文件名
                        filename = content_disposition.split("filename=")[1].strip("'\"")
                        if self.filename_filter is not None:
                            filename_pattern = re.compile(self.filename_filter)
                            if not filename_pattern.match(filename):
                                self.log_warning(f'filename filtered:{filename}, abort downloading')
                                return destination, None
                    else:
                        filename = str(datetime.datetime.now())
                if not self.quick_look and self.check_filename and self.check_data_scene_exist(filename):
                    self.log_warning(f"Scene already exists, skip downloading: {filename}.")
                    if self.time_sleep:
                        self.log_progress(f"Thread Sleep 20s to avoid frequent requests.")
                        time.sleep(20)
                    return destination, None

                if not self.quick_look and self.is_compressed_file(filename):  # zip等压缩格式
                    file_name_without_extension, _ = os.path.splitext(filename)
                    file_prefix = file_name_without_extension
                else:  # 非压缩文件 且不是预览图 如hdf
                    file_prefix = filename
                # 检查目标路径是否已经有下载完成文件 如果有直接返回
                if os.path.exists(os.path.join(destination, file_prefix)):
                    self.log_progress(f"Already downloaded {file_prefix} to {destination}, abort")
                    return destination, file_prefix
                # 添加下载开始的日志信息
                self.log_progress(f"downloading data {filename}, URL: {url}")
                content_size += int(response.headers["content-length"])
                with tqdm(total=content_size, unit='B', unit_scale=True,
                          disable=(not self.enable_processbar),
                          desc='Downloading ' + filename, position=bar_position, initial=initial) as pbar:
                    with open(os.path.join(destination, filename), 'wb') as file:
                        for chunk in response.iter_content(chunk_size=self.chunk_size):
                            file.write(chunk)
                            pbar.update(len(chunk))
                response.close()
                self.log_progress(f"Downloaded {filename} to {destination}")
                if self.quick_look:
                    return destination, filename
                if decompress and os.path.isfile(os.path.join(destination, filename)):
                    self.handle_pack_archive(destination, filename)
                return destination, file_prefix
            except requests.exceptions.HTTPError as e:
                retries += 1
                if retries < max_retries:
                    if e.response is not None:
                        if e.response.status_code == 401:  # 检查是否是未经授权的错误
                            self.log_warning("401 Unauthorized. Re-authenticating...")
                            self.authenticate()  # 重新获取token
                        elif e.response.status_code == 429:  # 频繁请求导致错误
                            sleep_time = 5 * (2 ** retries)
                            if sleep_time >= 40:
                                sleep_time = 40
                            self.log_progress(f"Thread Sleep {sleep_time}s to avoid frequent requests.")
                            time.sleep(sleep_time)  # 长时间休眠
                    self.log_warning(f"Download failed: {str(e)}. Retrying {retries}/{max_retries}")
                    if not self.quick_look:
                        if self.time_sleep:
                            self.log_progress(f"Thread Sleep 10s to avoid frequent requests.")
                            time.sleep(10)
            except ReadError as ex:
                self.handle_error(f"Error decompressing file: {str(ex)}", False)
                return destination, None
            except ConnectionResetError as e:
                retries += 1
                self.handle_error(f"Connection reset error: {str(e)}", False)
                self.log_warning(f"Download failed: {e}. Retrying {retries}/{max_retries}")
            except ConnectionError as e:
                retries += 1
                self.handle_error(f"Connection error: {str(e)}", False)
            except FileExistsError as e:
                retries += 1
                file_dir = os.path.join(destination, os.path.splitext(os.path.basename(filename))[0])
                self.handle_error(f"{str(e)}: {file_dir}", False)
                if os.path.exists(file_dir) and os.path.isdir(file_dir):
                    self.log_warning(f"Directory {file_dir} already exists, removing...")
                    safe_remove_file(file_dir)
            except Exception as e:
                retries += 1
                self.log_warning(f"Download failed: {e}. Retrying {retries}/{max_retries}")
                if not self.quick_look:
                    if self.time_sleep:
                        self.log_progress(f"Thread Sleep 10s to avoid frequent requests.")
                        time.sleep(10)
        if retries >= max_retries:
            self.handle_error(
                f"Max retries reached. Failed to download {filename} after {max_retries} attempts." +
                f"URL: {url}", False)
            if filename is not None:
                os.remove(os.path.join(destination, filename))
            return destination, None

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
                                               None, index, decompress, max_retries)
                               for index, url in enumerate(self.scenes_download)]
                else:
                    futures = [executor.submit(self.download_data_stream, url, dest,
                                               None, index, decompress, max_retries)
                               for index, (url, dest) in enumerate(zip(self.scenes_download, destinations))]
                # 等待所有任务完成
                wait(futures, return_when=ALL_COMPLETED)
        except Exception as e:
            self.handle_error(f"Multi-threaded download error: {str(e)}")
