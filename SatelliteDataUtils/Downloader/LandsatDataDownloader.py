# -*- coding: utf-8 -*-
import logging
import os
import re
import time
from datetime import datetime
import json
from SatelliteDataUtils.Downloader.BaseDataDownloader import BaseDataDownloader
import requests
from urllib.parse import urlparse, parse_qs


class LandsatDataDownloader(BaseDataDownloader):
    def __init__(self, username, password, download_path="./", enable_logging=False, log_filename="debug.log",
                 log_level=logging.INFO, max_workers=5, proxies=None, check_filename=True,
                 filename_filter=None, enable_processbar=True):
        self.datasets = None
        self.dataset_name = None
        landsat_base_url = "https://m2m.cr.usgs.gov/api/api/json/stable/"
        landsat_base_url = 'https://m2m.cr.usgs.gov/api/api/json/stable/login-token'

        super(LandsatDataDownloader, self).__init__(landsat_base_url, username, password, download_path=download_path,
                                                    log_filename=log_filename,
                                                    enable_logging=enable_logging, log_level=log_level,
                                                    max_workers=max_workers, proxies=proxies,
                                                    check_filename=check_filename,
                                                    filename_filter=filename_filter,
                                                    enable_processbar=enable_processbar)
        self.authenticate()

    def check_data_scene_exist(self, image_identification):
        if not isinstance(image_identification, str):
            return False
        if '.' in image_identification:
            # 获取文件名和扩展名
            file_name, _ = os.path.splitext(image_identification)
            image_identification = file_name
        return super().check_data_scene_exist(image_identification)

    def authenticate(self):
        super().authenticate()
        try:
            payload = {'username': self.username, 'password': self.password}
            response = self.send_request("login", data=payload)
            if response is not None:
                self.apikey = response
                self.log_progress(f"Authentication successful : API key {self.apikey} received")
                return 'success'
            else:
                raise RuntimeError('authenticate: Get API key failed.')
        except Exception as e:
            self.handle_error(f"{str(e)}")
            return None

    def send_request(self, url, data):
        retries = 0
        while retries < self.max_retries:
            try:
                json_data = json.dumps(data)
                headers = {'X-Auth-Token': self.apikey} if self.apikey else {}
                response = requests.post(self.base_url + url, json_data, headers=headers, proxies=self.proxies)
                response.raise_for_status()
                output = json.loads(response.text)
                if 'errorCode' in output and output['errorCode'] is not None:
                    self.handle_error(f"Unexpected error: {output['errorCode']} - {output['errorMessage']}")
                    retries += 1
                return output['data']
            except requests.exceptions.HTTPError as e:
                retries += 1
                if e.response.status_code == 401:
                    self.handle_error("Authentication failed. Reauthenticate...", False)
                    self.authenticate()
                elif e.response.status_code == 404:
                    self.handle_error("Resource not found. Check the URL.", False)
                elif e.response.status_code == 500:
                    self.handle_error("Internal server error. Please try again later.", False)
                elif e.response.status_code == 429:
                    self.log_warning("Too many requests. Please wait a few seconds and try again.")
                    time.sleep(10)
                else:
                    self.handle_error(f"Unknown HTTP error: {str(e)}", False)
            except Exception as e:
                retries += 1
                self.handle_error(f"{str(e)}")
        if retries >= self.max_retries:
            self.handle_error("Maximum number of retries reached in send_request. Aborting...")
            return None

    def search_dataset(self, catalog=None, category_id=None, dataset_name=None,
                       start_date=None, end_date=None,
                       spatial_filter_type='mbr', bbox=None, geojson=None,
                       sort_direction=None, sort_field=None
                       ):
        try:
            payload = {}
            if catalog is not None and isinstance(catalog, str):
                payload['catalog'] = catalog
            if category_id is not None and isinstance(category_id, str):
                payload['categoryId'] = category_id
            if dataset_name is not None and isinstance(dataset_name, str):
                payload['datasetName'] = dataset_name
                self.dataset_name = dataset_name
            else:
                self.handle_error(f'Unknown datasetName value:{dataset_name}, abort')
            # 构建时间过滤器
            if start_date is not None and end_date is not None:
                if isinstance(start_date, str) and isinstance(end_date, str):
                    temporal_filter = {'start': start_date, 'end': end_date}
                    payload['temporalFilter'] = temporal_filter
            # 构建空间过滤器
            if spatial_filter_type is not None:
                if isinstance(spatial_filter_type, str):
                    if spatial_filter_type.lower() == 'mbr' and isinstance(bbox, list):
                        if len(bbox) != 4:
                            self.handle_error(r'Invalid bbox. It should be a list of 4 values '
                                              r'(latitude and longitude for lowerLeft and upperRight).')
                        else:
                            spatial_filter = {
                                'filterType': 'mbr',
                                'lowerLeft': {'latitude': bbox[0], 'longitude': bbox[1]},
                                'upperRight': {'latitude': bbox[2], 'longitude': bbox[3]}
                            }
                            payload['spatialFilter'] = spatial_filter
                    elif spatial_filter_type.lower() == 'geojson' and isinstance(geojson, dict):
                        spatial_filter = {
                            'filterType': 'geojson',
                            'geoJson': geojson
                        }
                        payload['spatialFilter'] = spatial_filter
            if sort_direction is not None and isinstance(sort_direction, str):
                payload['sortDirection'] = sort_direction
            if sort_field is not None and isinstance(sort_field, str):
                payload['sortField'] = sort_field
            # 发送搜索请求
            datasets = self.send_request("dataset-search", payload)
            self.log_progress(f"Found {len(datasets)} datasets")
            self.datasets = datasets
            return datasets

        except Exception as e:
            self.handle_error(f"Error during data search: {str(e)}")

    def search_scene(self, start_date=None, end_date=None,
                     spatial_filter_type='mbr', bbox=None, geojson=None,
                     cloud_min=None, cloud_max=None, unknown_cloud=True,
                     sort_direction=None, sort_field=None,
                     starting_number=0, max_results=5, max_retries=3):
        super().search_scene()
        for dataset in self.datasets:
            self.scenes_download = []
            if dataset['datasetAlias'] != self.dataset_name:
                self.log_progress("Found dataset " + dataset['collectionName'] + " but skipping it.\n")
                continue
            sceneFilter = {}
            if (start_date is not None and end_date is not None
                    and isinstance(start_date, str) and isinstance(end_date, str)):
                acquisition_filter = {'start': start_date, 'end': end_date}
                sceneFilter['acquisitionFilter'] = acquisition_filter
            if spatial_filter_type is not None:
                if isinstance(spatial_filter_type, str):
                    if spatial_filter_type.lower() == 'mbr' and isinstance(bbox, list):
                        if len(bbox) != 4:
                            self.handle_error(r'Invalid bbox. It should be a list of 4 values '
                                              r'(latitude and longitude for lowerLeft and upperRight).')
                        else:
                            spatial_filter = {
                                'filterType': 'mbr',
                                'lowerLeft': {'latitude': bbox[0], 'longitude': bbox[1]},
                                'upperRight': {'latitude': bbox[2], 'longitude': bbox[3]}
                            }
                            sceneFilter['spatialFilter'] = spatial_filter
                    elif spatial_filter_type.lower() == 'geojson' and isinstance(geojson, dict):
                        spatial_filter = {
                            'filterType': 'geojson',
                            'geoJson': geojson
                        }
                        sceneFilter['spatialFilter'] = spatial_filter
            if cloud_min is not None and cloud_max is not None:
                cloud_cover_filter = {'max': cloud_max,
                                      'min': cloud_min,
                                      'includeUnknown': unknown_cloud}
                sceneFilter['cloudCoverFilter'] = cloud_cover_filter

            payload = {'datasetName': dataset['datasetAlias']}
            if starting_number is not None:
                payload['startingNumber'] = starting_number
            if max_results is not None:
                payload['maxResults'] = max_results
            if sceneFilter:
                payload['sceneFilter'] = sceneFilter
            if sort_direction is not None:
                payload['sortDirection'] = sort_direction
            if sort_field is not None:
                payload['sortField'] = sort_field
            self.log_progress("Searching scenes...")

            scenes = self.send_request("scene-search", payload)

            # 有结果返回
            if scenes['recordsReturned'] > 0:
                scene_ids = []  # 获取所有景Id
                for result in scenes['results']:
                    scene_ids.append(result['entityId'])
                # NOTE :: 场景列表不能超过50000个项目
                payload = {'datasetName': dataset['datasetAlias'], 'entityIds': scene_ids}

                download_options = self.send_request("download-options", payload)

                # 聚合可用场景列表
                downloads = []
                for product in download_options:
                    if product['available']:
                        downloads.append({'entityId': product['entityId'],
                                          'productId': product['id']})

                if downloads:
                    requested_downloads_count = len(downloads)
                    # 为下载请求设置标签
                    label = datetime.now().strftime("%Y%m%d_%H%M%S")
                    payload = {'downloads': downloads,
                               'label': label}
                    # 调用下载以获取直接下载URL
                    request_results = self.send_request("download-request", payload)
                    # PreparingDownloads有一个可以使用的有效链接，但数据可能无法立即获得
                    # 调用下载检索方法以获取可立即下载的下载URL
                    if request_results['preparingDownloads'] is not None and len(
                            request_results['preparingDownloads']) > 0:
                        payload = {'label': label}
                        more_download_urls = self.send_request("download-retrieve", payload)
                        download_ids = []
                        for download in more_download_urls['available']:
                            if str(download['downloadId']) in request_results['newRecords'] or str(
                                    download['downloadId']) in request_results['duplicateProducts']:
                                download_ids.append(download['downloadId'])
                                parsed_url = urlparse(download['url'])
                                query_parameters = parse_qs(parsed_url.query)
                                if 'size' in query_parameters and 'type' in query_parameters:
                                    if query_parameters['size'][0] is not None and query_parameters['type'][
                                        0] is not None:
                                        continue
                                self.scenes_download.append(download['url'])
                                self.log_progress("available DOWNLOAD: " + download['url'])
                        for download in more_download_urls['requested']:
                            if str(download['downloadId']) in request_results['newRecords'] or str(
                                    download['downloadId']) in request_results['duplicateProducts']:
                                download_ids.append(download['downloadId'])
                                parsed_url = urlparse(download['url'])
                                query_parameters = parse_qs(parsed_url.query)
                                if 'size' in query_parameters and 'type' in query_parameters:
                                    if query_parameters['size'][0] is not None and query_parameters['type'][
                                        0] is not None:
                                        continue
                                self.scenes_download.append(download['url'])
                                self.log_progress("available DOWNLOAD: " + download['url'])
                        # 如果没有得到所有请求下载的url，在30秒后再次调用下载检索方法
                        retrying_count = 0
                        while (len(download_ids) < (requested_downloads_count - len(request_results['failed']))
                               and retrying_count < max_retries):
                            retrying_count += 1
                            preparing_downloads = requested_downloads_count - len(download_ids) - len(
                                request_results['failed'])
                            self.log_progress(str(preparing_downloads) + "downloads are not available. Waiting for 30 "
                                                                         "seconds.")
                            time.sleep(30)
                            self.log_progress("Trying to retrieve data")
                            more_download_urls = self.send_request("download-retrieve", payload)
                            for download in more_download_urls['available']:
                                if download['downloadId'] not in download_ids and (
                                        str(download['downloadId']) in request_results['newRecords'] or
                                        str(download['downloadId']) in request_results['duplicateProducts']):
                                    download_ids.append(download['downloadId'])
                                    parsed_url = urlparse(download['url'])
                                    query_parameters = parse_qs(parsed_url.query)
                                    if 'size' in query_parameters and 'type' in query_parameters:
                                        if (query_parameters['size'][0] is not None
                                                and query_parameters['type'][0] is not None):
                                            continue
                                    self.scenes_download.append(download['url'])
                                    self.log_progress("available DOWNLOAD: " + download['url'])

                    else:
                        self.scenes_download = []
                        # 获取要下载的文件列表
                        for download in request_results['availableDownloads']:
                            parsed_url = urlparse(download['url'])
                            query_parameters = parse_qs(parsed_url.query)
                            if 'size' in query_parameters and 'type' in query_parameters:
                                if query_parameters['size'][0] is not None and query_parameters['type'][0] is not None:
                                    continue
                            self.scenes_download.append(download['url'])
                            self.log_progress("available DOWNLOAD: " + download['url'])
                    self.log_progress("All downloads are available to download.")
            else:
                self.log_progress("Search found no results.\n")


if __name__ == "__main__":

    # os.environ['http_proxy'] = 'http://127.0.0.1:7890'
    # os.environ['https_proxy'] = 'https://127.0.0.1:7890'

    # DATA_PRODUCTS_II = {
    #     "landsat_tm_c1": "5e83d08fd9932768",
    #     "landsat_etm_c1": "5e83a507d6aaa3db",
    #     "landsat_8_c1": "5e83d0b84df8d8c2",
    #     "landsat_tm_c2_l1": "5e83d0a0f94d7d8d",
    #     "landsat_etm_c2_l1": "5e83d0d08fec8a66",
    #     "landsat_ot_c2_l1": "5e81f14f92acf9ef",
    #     "landsat_tm_c2_l2": "5e83d11933473426",
    #     "landsat_etm_c2_l2": "5e83d12aed0efa58",
    #     "landsat_ot_c2_l2": "5e83d14fec7cae84",
    #     "sentinel_2a": "5e83a42c6eba8084",
    # }

    username = "han@usgs"
    password = "oRx3dgeKUVlNveAW57dEtzD0QDSHr@w9SGEmNqyz31cyAD_azCOu0UYOI40lwd4v"

    downloader = LandsatDataDownloader(username, password, download_path=r"D:/temp", enable_processbar=True,
                                       enable_logging=True, log_level=logging.INFO, max_workers=1)
    # 数据集搜索
    downloader.search_dataset(dataset_name="landsat_ot_c2_l1", start_date='2020-01-01', end_date='2020-05-30',
                              spatial_filter_type='mbr', bbox=[0, 0, 30, 100], sort_field=None, sort_direction='asc')
    # 场景搜索
    downloader.search_scene(start_date="2020-01-01", end_date="2020-12-31", spatial_filter_type='mbr',
                            bbox=[30, 120, 40, 130], cloud_min=0, cloud_max=100, unknown_cloud=True,
                            sort_direction='asc',
                            starting_number=0, max_results=1)

    urls = downloader.scenes_download
    for url in urls:
        print(url)
    # 下载数据
    # downloader.download_data_multi_thread()
