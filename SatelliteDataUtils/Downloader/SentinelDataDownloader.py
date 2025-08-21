# -*- coding: utf-8 -*-
import logging
import time
from datetime import datetime
import os
import shutil

# from Demos.win32cred_demo import username

from SatelliteDataUtils.Downloader.BaseDataDownloader import BaseDataDownloader
import requests
import re
from tqdm import tqdm
from openpyxl import load_workbook
import csv
import geopandas as gpd


from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_make_dir


class SentinelDataDownloader(BaseDataDownloader):
    def __init__(self, username, password, download_path="./", enable_logging=False, log_filename="debug.log",
                 log_level=logging.INFO, max_workers=5, proxies=None, check_filename=True, filename_filter=None,
                 quick_look=False, enable_processbar=True, cache_dir=None):
        self.dataset_name = None
        self.spatial_filter = None
        self.temporal_filter = None
        self.collections = [
            "SENTINEL-1", "SENTINEL-2", "SENTINEL-3", "SENTINEL-5P", "SENTINEL-6", "SENTINEL-1-RTC",
            "SMOS", "ENVISAT", "LANDSAT-5", "LANDSAT-7", "LANDSAT-8", "COP-DEM", "TERRAAQUA", "S2GLC"
        ]
        self.area_types = ['polygon', 'point']
        self.orderby_options = ["ContentDate/Start", "ContentDate/End",
                                "PublicationDate", "ModificationDate"]
        self.expand_options = ['Attributes', 'Assets']
        self.scenes_count = None
        self.cache_dir = cache_dir
        self.download_base_url = 'https://zipper.dataspace.copernicus.eu/odata/v1/Products'
        self.quicklook_download_base_url = 'https://catalogue.dataspace.copernicus.eu/odata/v1/Assets'
        sentinel_search_base_url = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
        self.download_scene_info = []
        super(SentinelDataDownloader, self).__init__(base_url=sentinel_search_base_url,
                                                     username=username,
                                                     password=password,
                                                     download_path=download_path,
                                                     log_filename=log_filename,
                                                     enable_logging=enable_logging, log_level=log_level,
                                                     max_workers=max_workers, proxies=proxies,
                                                     check_filename=check_filename,
                                                     filename_filter=filename_filter,
                                                     quick_look=quick_look,
                                                     enable_processbar=enable_processbar)
        self.authenticate()

    def check_data_scene_exist(self, image_identification):
        """
        检查数据库中是否存在指定标识的数据场景
        check if the data scene exists in the database
        :param image_identification: 检索存在性的图像标识 image identification for existence check
        :return: True or False, 图像是否存在 image exists or not
        """
        if not isinstance(image_identification, str):
            return False
        pattern = re.compile(r'^\w{3}_\w{6}_(\d{8}T\d{6})_\w{5}_\w{4}_(\w{6})_\d{8}T\d{6}')
        match = pattern.search(image_identification)
        file_prefix = match.group(2) + '_' + match.group(1)
        return super(SentinelDataDownloader, self).check_data_scene_exist(file_prefix)

    def check_scene_exists_in_directory(self, scene_name, directory):
        """
        检查指定目录中是否已经存在该景影像
        check if the scene already exists in the specified directory
        :param scene_name: 景影像名称 scene name
        :param directory: 检查目录 check directory
        :return: True or False, 景影像是否存在 scene exists or not
        """
        if not os.path.exists(directory):
            return False
        
        # 检查.SAFE目录是否存在
        safe_dir = os.path.join(directory, f"{scene_name}.SAFE")
        if os.path.exists(safe_dir) and os.path.isdir(safe_dir):
            return True
        
        # 检查.zip文件是否存在
        zip_file = os.path.join(directory, f"{scene_name}.zip")
        if os.path.exists(zip_file) and os.path.isfile(zip_file):
            return True
        
        # 检查目录中是否有以该景名开头的文件或目录
        for item in os.listdir(directory):
            if item.startswith(scene_name):
                item_path = os.path.join(directory, item)
                if os.path.exists(item_path):
                    return True
        
        return False

    def extract_scene_name_from_url(self, url):
        """
        从下载URL中提取景影像名称
        extract scene name from download URL
        :param url: 下载URL download URL
        :return: 景影像名称 scene name
        """
        try:
            # 从URL中提取产品ID
            if 'Products(' in url and ')/$value' in url:
                product_id = url.split('Products(')[1].split(')/$value')[0].strip("'")
                return product_id
            else:
                # 如果URL格式不匹配，返回None
                return None
        except Exception:
            return None

    def date_format(self, date_str):
        """
        将日期字符串转换为标准格式 'YYYY-MM-DDTHH:MM:SS'
        Change date string to standard format 'YYYY-MM-DDTHH:MM:SS'
        :param date_str: 日期字符串 date string
        :return:  标准格式的日期字符串 standard format date string
        """
        try:
            # 尝试解析日期字符串
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            # 如果解析成功，补齐时间部分为'00:00:00'并返回
            return dt.strftime('%Y-%m-%dT00:00:00')
        except ValueError:
            try:
                # 尝试解析带有时间的日期字符串
                dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
                # 如果解析成功，返回格式化后的字符串
                return dt.strftime('%Y-%m-%dT%H:%M:%S')
            except ValueError:
                # 如果无法解析，抛出错误
                self.handle_error('Invalid date format. Supported formats: YYYY-MM-DD, YYYY-MM-DD HH:MM:SS')

    def authenticate(self):
        """
        身份验证
        初始化类时调用此方法以验证用户凭据并获取访问令牌 init method to validate user credentials and get access token
        :return: ‘success’ or None
        """
        super().authenticate()
        try:
            if self.cache_dir is not None:
                cache_dir = self.cache_dir
            else:
                cache_dir = os.path.join(os.getcwd(), 'cache')
            cache_path = os.path.join(cache_dir, 'access_token')
            if os.path.isfile(cache_path):
                # 获取文件的创建时间
                creation_time = os.path.getctime(cache_path)
                # 获取当前时间
                current_time = time.time()
                # 计算当前时间与文件创建时间之间的时间间隔（单位：秒）
                time_interval = current_time - creation_time
                # 定义10分钟的时间间隔（单位：秒）
                ten_minutes = 10 * 60
                if time_interval > ten_minutes:
                    # 删除文件
                    self.log_progress(f"Cache timeout, regenerate token...")
                    os.remove(cache_path)
                else:
                    with open(cache_path, 'r') as f:
                        self.apikey = f.read()
                        self.session.headers.update({'Authorization': f'Bearer {self.apikey}'})
                        self.log_progress(f"Access token found in cache: {self.apikey}")
                        return 'success'
            data = {
                "client_id": "cdse-public",
                "username": self.username,
                "password": self.password,
                "grant_type": "password",
            }
            response = self.session.post(
                "https://identity.dataspace.copernicus.eu"
                "/auth/realms/CDSE/protocol/openid-connect/token", data=data, proxies=self.proxies)
            response.raise_for_status()
            access_token = response.json().get("access_token")
            if not access_token:
                raise ValueError("Access token not found in the response. Access token creation failed. ")
            self.apikey = access_token
            if not os.path.exists(cache_dir):
                safe_make_dir(cache_dir)
            with open(os.path.join(cache_dir, 'access_token'), 'w') as f:
                f.write(access_token)
            self.session.headers.update({'Authorization': f'Bearer {access_token}'})
            self.log_progress(f"Authentication successful. Access token {self.apikey} created.")
            return 'success'
        except requests.exceptions.HTTPError as e:
            self.handle_error(f"HTTP error during authentication: {str(e)}, response info {e.response.text}")
            return None
        except Exception as e:
            self.handle_error(f"{str(e)}")
            return None

    def send_request(self, url, data):
        """
        解析参数字典, 发送GET请求
        explain the parameter dictionary and send a GET request
        :param url: 请求的URL request URL
        :param data: 参数字典 parameter dictionary
        :return: 结果列表，包含产品信息 result list containing product information
        """
        retries = 0
        while retries <= self.max_retries:
            query_string = ''
            try:
                filter_param = data.get('filter', {})
                if filter_param:  # 字典非空，添加 $filter 到查询字符串
                    query_string += "$filter="
                for option, value in filter_param.items():
                    if option == "Name" and value:
                        if isinstance(value, str):
                            query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                            query_string += f"contains(Name,'{value}') "
                        elif isinstance(value, list):
                            query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                            query_string += " and ".join([f"contains(Name,'{item}')" for item in value])
                            query_string += " "
                    elif option == "ContentDate":
                        start_date = value.get('start_date', '')
                        end_date = value.get('end_date', '')
                        query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                        query_string += (f"ContentDate/Start ge {start_date}.000Z "
                                         f"and ContentDate/Start lt {end_date}.000Z ")
                    elif option == "Collection" and value:
                        query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                        query_string += f"Collection/Name eq '{value}' "
                    elif option == "GeographicCriteria":
                        area_type = value.get('area_type', '')
                        coordinates = value.get('coordinates', '')
                        if area_type == "polygon":
                            query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                            query_string += f"OData.CSC.Intersects(area=geography'SRID=4326;POLYGON{coordinates}') "
                        elif area_type == "point":
                            query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                            query_string += f"OData.CSC.Intersects(area=geography'SRID=4326;POINT{coordinates}') "
                    elif option == "Attributes":
                        for attribute in value:
                            attribute_name = attribute.get('name', '')
                            attribute_value = attribute.get('value', '')
                            attribute_type = attribute.get('type', '')
                            if attribute_name and attribute_value and attribute_type:
                                query_string += "and " if query_string and not query_string.endswith("$filter=") else ""
                                if attribute_name == "cloudCover" and attribute_type == "Double":
                                    cloud_cover_min = attribute_value.get('min', 0)
                                    cloud_cover_max = attribute_value.get('max', 100)
                                    query_string += (f"Attributes/OData.CSC.{attribute_type}"
                                                     f"Attribute/any(att:att/Name eq '{attribute_name}'"
                                                     f" and att/OData.CSC.{attribute_type}"
                                                     f"Attribute/Value ge {cloud_cover_min}) and ")
                                    query_string += (f"Attributes/OData.CSC.{attribute_type}"
                                                     f"Attribute/any(att:att/Name eq '{attribute_name}'"
                                                     f" and att/OData.CSC.{attribute_type}"
                                                     f"Attribute/Value le {cloud_cover_max}) ")
                orderby_param = data.get('orderby', {})
                if orderby_param:
                    query_string = query_string.strip()
                    query_string += "&$orderby="
                    orderby_option = orderby_param.get('option', '')
                    orderby_direction = orderby_param.get('direction', 'asc')  # 默认为升序
                    if orderby_option in self.orderby_options:
                        query_string += f"{orderby_option} {orderby_direction} "
                top_param = data.get('top', 20)
                if top_param:
                    query_string = query_string.strip()
                    query_string += f"&$top={top_param}"
                skip_param = data.get('skip', 0)
                if skip_param:
                    query_string = query_string.strip()
                    query_string += f"&$skip={skip_param}"
                count_param = data.get('count', 'False')
                if count_param:
                    query_string = query_string.strip()
                    query_string += f"&$count={count_param}"
                expand_param = data.get('expand', '')
                if expand_param in self.expand_options:
                    # Attributes: see the metadata of the results
                    # Assets: list additional assets of products, including quicklook
                    query_string = query_string.strip()
                    query_string += f"&$expand={expand_param}"
                if query_string:
                    url += '?' + query_string.strip()
                self.log_progress(f"Sent request to {url}.")
                response = self.session.get(url, proxies=self.proxies)
                self.log_progress(f"received status code: {response.status_code}")
                response.raise_for_status()
                response_json = response.json()
                if 'detail' in response_json:
                    error_message = response_json['detail']['message']
                    self.handle_error(f"Error in request: {error_message}", False)
                    retries += 1
                # 获取产品信息
                if 'quick_look' in data.keys() and data['quick_look']:
                    result_list = []
                    for item in response_json.get('value', []):
                        if 'Assets' in item.keys():
                            for asset in item['Assets']:
                                if isinstance(asset['Type'], str) and asset['Type'].upper() == 'QUICKLOOK':
                                    result_list.append([item['Id'], item['Name'], asset['DownloadLink']])
                elif 'choose_min_cloud' in data.keys() and data['choose_min_cloud']:
                    min_cloud_cover = 100
                    current_min_cloud_scene = []
                    for item in response_json.get('value', []):
                        if 'Attributes' in item.keys():
                            cloud_cover = 100
                            for attribute in item['Attributes']:
                                if attribute['Name'] == 'cloudCover':
                                    cloud_cover = attribute['Value']
                                    break
                            if cloud_cover < min_cloud_cover:
                                min_cloud_cover = cloud_cover
                                current_min_cloud_scene = [item['Id'], item['Name']]
                    result_list = [current_min_cloud_scene]
                else:
                    result_list = [[item['Id'], item['Name']] for item in response_json.get('value', [])]
                if not result_list or result_list[0] == []:
                    self.log_warning('No results found.')
                    return []
                if count_param:  # 获取计数
                    self.scenes_count = response_json.get('@odata.count', len(result_list))
                    self.log_progress(f"Received {self.scenes_count} scenes.")
                response.close()
                return result_list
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
                    time.sleep(15)
                else:
                    self.handle_error(f"HTTP error: {str(e)}", False)
            except Exception as e:
                retries += 1
                self.handle_error(f"An unexpected error occurred: {str(e)}", False)

        if retries >= self.max_retries:
            self.handle_error("Max retries exceeded. Failed to send request.")
            return None

    def search_scene(self, query_name=None, start_date=None, end_date=None, collection=None,
                     area_type='polygon', coordinates=None, cloud_min=None, cloud_max=None,
                     orderby_option=None, orderby_direction=None,
                     starting_number=0, max_results=1000, count=False, expand=None, max_retries=3, validate_url=False,
                     quick_look=False, choose_min_cloud=False):
        """
        搜索场景, 通过指定的参数搜索产品
        :param query_name: 搜索产品名称关键字，输入一个字符串/列表
        :param start_date: 开始日期，输入一个日期字符串，格式为'YYYY-MM-DD'或'YYYY-MM-DD HH:MM:SS'
        :param end_date: 结束日期，输入一个日期字符串，格式为'YYYY-MM-DD'或'YYYY-MM-DD HH:MM:SS'
        :param collection: 数据集合，可选项为['SENTINEL-1', 'SENTINEL-2', 'SENTINEL-3', 'SENTINEL-5P', 'SENTINEL-6',
        'SENTINEL-1-RTC', 'SMOS', 'ENVISAT', 'LANDSAT-5', 'LANDSAT-7', 'LANDSAT-8', 'COP-DEM', 'TERRAAQUA', 'S2GLC']
        :param area_type: 区域类型，可选项为['polygon', 'point']
        :param coordinates: 区域坐标，如果area_type为'polygon'，则为多边形坐标列表，如[(180,0),(0,90),(-180,0),(0,-90)];如果area_type为'point'，则为点坐标元组，如(100,30)
        :param cloud_min: 云量最小值，是一个0-100之间的浮点数
        :param cloud_max: 云量最大值，是一个0-100之间的浮点数
        :param orderby_option: 排序选项，可选项为['ContentDate/Start', 'ContentDate/End', 'PublicationDate', 'ModificationDate']
        :param orderby_direction: 排序方向，可选项为['asc', 'desc']
        :param starting_number: 起始编号, 默认为0, 跳过前starting_number个结果
        :param max_results: 返回的最大结果数，数目过大可能会导致请求失败，建议不超过100
        :param count: 是否返回结果计数，此参数为True时，返回结果中会包含@odata.count字段，使用此选项会影响查询性能
        :param expand: 扩展选项，可选项为['Attributes', 'Assets'], 'Attributes'用于查看结果的元数据，'Assets'用于查看产品的附加资产，包括快速查看
        :param max_retries: 最大重试次数
        :param validate_url: 是否验证下载链接, 此方法会验证下载链接是否有效，对于重定向连接会自动到达最终链接，如果无效则不会将链接添加到下载列表中
        :param quick_look: 是否下载快速查看图像，如果为True，则会将expand设置为'Assets'，并且会下载快速查看图像
        :param choose_min_cloud: 是否设置最小云量 这将会筛选出结果集合中最小云量结果
        :return: 失败时返回None
        """
        self.scenes_download = []
        self.download_scene_info = []
        super().search_scene()
        search_dict = {}
        # 添加filter参数
        if (query_name or start_date or end_date or collection or coordinates
                or cloud_min is not None or cloud_max is not None):
            search_dict['filter'] = {}
            if query_name:
                search_dict['filter']['Name'] = query_name
            if start_date or end_date:
                search_dict['filter']['ContentDate'] = {}
                if start_date:
                    search_dict['filter']['ContentDate']['start_date'] = self.date_format(start_date)
                if end_date:
                    search_dict['filter']['ContentDate']['end_date'] = self.date_format(end_date)
            if collection:
                if collection not in self.collections:
                    self.handle_error(
                        f"Invalid collection: {collection}."
                        f" Available collections are {', '.join(self.collections)}")
                search_dict['filter']['Collection'] = collection
            if coordinates:
                result_string = ''
                if area_type not in self.area_types:
                    self.handle_error(f"Invalid area_type: {area_type}. "
                                      f"Available area_types are {', '.join(self.area_types)}")
                if area_type == 'polygon':
                    if not all(isinstance(coord, tuple) and len(coord) == 2 for coord in coordinates):
                        self.handle_error("Invalid coordinates format. "
                                          "Polygon must use a list of tuples "
                                          "with each tuple having exactly two elements.")
                    # 检查第一个和最后一个元组是否相等
                    if coordinates[0] != coordinates[-1]:
                        # 如果不相等，在列表最后增加与第一个元素相同的元素
                        coordinates.append(coordinates[0])
                        self.log_warning(f'Coordinates list automatically adjusted to ensure that '
                                         f'it starts and ends with the same point. '
                                         f'Updated coordinates: {coordinates}')
                    result_string = f"(({','.join([f'{x} {y}' for x, y in coordinates])}))"
                elif area_type == 'point':
                    if not (isinstance(coordinates, tuple) and len(coordinates) == 2):
                        self.handle_error("Invalid coordinates format. "
                                          "Point must use a tuple with exactly two elements.")
                    result_string = f'({coordinates[0]} {coordinates[1]})'
                search_dict['filter']['GeographicCriteria'] = {
                    'area_type': area_type if area_type is not None else 'asc',
                    'coordinates': result_string
                }
            if cloud_min is not None or cloud_max is not None:
                search_dict['filter']['Attributes'] = [
                    {
                        'name': 'cloudCover',
                        'value': {
                            'min': cloud_min if cloud_min is not None else 0,
                            'max': cloud_max if cloud_max is not None else 100
                        },
                        'type': 'Double'
                    }
                ]
        if orderby_option:
            if orderby_option not in self.orderby_options:
                self.handle_error(f"Invalid orderby option. Choose from {', '.join(self.orderby_options)}.")
            if orderby_direction not in ['asc', 'desc']:
                self.handle_error("Invalid orderby direction. Choose 'asc' for ascending or 'desc' for descending.")
            # 添加orderby参数
            search_dict['orderby'] = {
                'option': orderby_option,
                'direction': orderby_direction
            }
        if max_results:
            if not isinstance(max_results, int):
                self.handle_error("Invalid max_results value. Please provide an integer.")
            # 添加top参数
            search_dict['top'] = max_results
        if starting_number:
            if not isinstance(starting_number, int):
                self.handle_error("Invalid starting_number value. Please provide an integer.")
            # 添加skip参数
            search_dict['skip'] = starting_number
        if count:
            if count not in [True, False, 0, 1]:
                self.handle_error("Invalid value for count. It should be True, False, 0, or 1.")
            search_dict['count'] = count
        if expand:
            if expand not in self.expand_options:
                self.handle_error(f'Invalid expand option: {expand}. Choose from {self.expand_options}.')
            search_dict['expand'] = expand
        if quick_look:
            if 'expand' not in search_dict.keys() or search_dict['expand'] != 'Assets':
                search_dict['expand'] = 'Assets'
                search_dict['quick_look'] = True
            self.log_warning(f"expand option is set to 'Assets' to enable quick look download.")
            self.quick_look = True
        else:
            self.quick_look = False
        if choose_min_cloud:
            search_dict['expand'] = 'Attributes'
            search_dict['choose_min_cloud'] = True
        result_list = self.send_request(self.base_url, search_dict)
        if not result_list:
            return None
        self.download_scene_info = result_list
        for item in result_list:
            if quick_look:
                download_url = item[2]
            else:
                product_id = item[0]
                download_url = self.download_base_url + f"({product_id})/$value"
            url = download_url
            if validate_url:
                retries = 0
                while retries < max_retries:
                    try:
                        response = self.handle_redirect(url)
                        response.raise_for_status()
                    except requests.exceptions.HTTPError as e:
                        retries += 1
                        if e.response is not None:
                            if e.response.status_code == 401:  # 检查是否是未经授权的错误
                                self.log_warning("401 Unauthorized. Re-authenticating...")
                                self.authenticate()  # 重新获取token
                            elif e.response.status_code == 400:  # 检查是否是无效请求的错误
                                if 'detail' in e.response.json():
                                    error_message = e.response.json()['detail']
                                else:
                                    error_message = e.response.json()
                                self.log_warning(f"400 Bad Request. Invalid URL. "
                                                 f"Message: {error_message}")
                                break
                            elif e.response.status_code == 404:  # 检查是否是无效请求的错误
                                self.log_warning("404 Not Found. Invalid URL.")
                                break
                            elif e.response.status_code == 429:  # 频繁请求导致错误
                                sleep_time = 5 * (2 ** retries)
                                if sleep_time >= 30:
                                    sleep_time = 30
                                self.log_warning(f"Thread Sleep {sleep_time}s to avoid frequent requests.")
                                time.sleep(sleep_time)  # 长时间休眠
                        self.log_warning(f"validate_url failed: {str(e)}. Retrying {retries}/{max_retries}")
                        self.log_progress(f"Thread Sleep 10s to avoid frequent requests.")
                    except Exception as e:
                        retries += 1
                        self.log_warning(f"validate_url failed: {str(e)}. Retrying {retries}/{max_retries}")
                        self.log_progress(f"Thread Sleep 10s to avoid frequent requests.")
            self.scenes_download.append(url)
            if download_url != url:
                self.log_progress(f"available DOWNLOAD: {download_url}. Real URL: {url}")
            else:
                self.log_progress(f"available DOWNLOAD: {url}")

    @staticmethod
    def process_directory(current_dir):
        # 保留文件名
        reserved_files = ['MTD_TL.xml']
        for reserved_file in reserved_files:
            reserved_file_path = os.path.join(current_dir, reserved_file)
            if os.path.exists(reserved_file_path):
                # 如果文件存在，保留之
                continue
            # 否则，从current_dir中查找并移动
            for root, dirs, files in os.walk(current_dir):
                for file in files:
                    if file == reserved_file:
                        shutil.move(os.path.join(root, file), reserved_file_path)
        # 递归搜索IMG_DATA目录
        img_data_dirs = [root for root, dirs, files in os.walk(current_dir) if 'IMG_DATA' in os.path.basename(root)]
        for img_data_dir in img_data_dirs:
            # 获取IMG_DATA目录下的所有文件
            img_data_files = [f for f in os.listdir(img_data_dir) if os.path.isfile(os.path.join(img_data_dir, f))]
            # 移动IMG_DATA目录下的所有文件到current_dir
            for img_data_file in img_data_files:
                src_path = os.path.join(img_data_dir, img_data_file)
                dest_path = os.path.join(current_dir, img_data_file)
                shutil.move(src_path, dest_path)
            reserved_files += img_data_files
        # 删除current_dir下除了保留的文件之外的其他文件和子目录
        for item in os.listdir(current_dir):
            item_path = os.path.join(current_dir, item)
            if os.path.isfile(item_path) and item not in reserved_files:
                os.remove(item_path)
            if os.path.isdir(item_path):
                shutil.rmtree(item_path)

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
            if os.path.isdir(os.path.join(destination, filename)):  # 是一个目录
                # 构建完整的目录路径
                full_path = os.path.join(destination, filename)

                # L2A数据数据会被清空，不要操作
                # 获取目录下的子目录
                # sub_dirs = [entry for entry in os.listdir(full_path) if os.path.isdir(os.path.join(full_path, entry))]
                # if sub_dirs and '.SAFE' in sub_dirs[0]:  # 是解压后未处理目录的文件夹，先处理目录
                #     self.process_directory(os.path.join(destination, filename))
                #     self.log_progress(f"Processing directory: {os.path.join(destination, filename)}")
                return destination, filename
            elif '.zip' in filename and os.path.isfile(os.path.join(destination, filename)):  # 是一个zip文件
                # 获取解压文件夹名称
                dirname, _ = os.path.splitext(filename)
                # self.process_directory(os.path.join(destination, dirname))
                self.log_progress(f"Processing directory: {os.path.join(destination, dirname)}")
                return destination, dirname
            elif self.quick_look and '.jpg' in filename:
                self.log_progress(f'Quick look image downloaded: {os.path.join(destination, filename)}')
                return destination, filename
            else:
                self.log_warning(f"Not a valid file or directory: {os.path.join(destination, filename)}")
                return destination, None
        except FileNotFoundError as e:
            self.handle_error(f"File or directory not found: {str(e)}")
        except PermissionError as e:
            self.handle_error(f"Permission error: {str(e)}")
        except Exception as e:
            self.handle_error(f"An unexpected error occurred: {str(e)}")

    def download_from_excel(self, excel_path,
                            # 景搜索参数，查找符合条件的景
                            query_name='L1C',  # 查询名称搜索关键字
                            collection='SENTINEL-2',  # 数据集名称
                            start_date='', end_date='',  # 采集时间过滤 Acquisition Filter
                            cloud_min=None, cloud_max=None,  # 云量范围过滤 CloudCover Filter
                            area_type=None, coordinates=None,  # 空间过滤 spatial Filter
                            orderby_option=None,
                            orderby_direction=None,
                            starting_number=0,
                            max_results=5,
                            count=False,
                            cache_file=False
                            ):
        """
        从excel文件中读取数据，搜索对应id和下载链接生成csv文件缓存
        输入的excel文件格式 e.g.
        FID	Name
        0	43SCC
        1	43SCD
        输出的csv文件格式 e.g.
        product_id	43SCC	https://zipper.dataspace.copernicus.eu/odata/v1/Products('product_id')/$value

        :param excel_path: 读取xlsx文件路径
        :param query_name: 查询名称搜索关键字
        :param collection: 数据集名称
        :param start_date: 开始日期
        :param end_date: 结束日期
        :param cloud_min: 云量最小值
        :param cloud_max: 云量最大值
        :param area_type: 空间过滤类型
        :param coordinates: 空间过滤坐标
        :param orderby_option: 排序选项
        :param orderby_direction: 排序方向
        :param starting_number: 起始编号
        :param max_results: 最大结果数
        :param count: 是否返回结果计数
        :param cache_file: 是否使用缓存CSV文件
        :return: 生成景的缓存CSV文件绝对路径/'success'消息
        """

        def write_lists_to_file(lists, file_path):
            with open(file_path, 'w', newline='') as file:
                writer = csv.writer(file, delimiter='\t')
                for lst in lists:
                    writer.writerow(lst)
            return os.path.abspath(file_path)

        def read_lists_from_file(file_path):
            lists = []
            pattern = re.compile(r'^\w{3}_\w{6}_(\d{8}T\d{6})_\w{5}_\w{4}_(\w{6})_\d{8}T\d{6}.SAFE$')
            with open(file_path, 'r', newline='') as file:
                reader = csv.reader(file, delimiter='\t')
                for lst in reader:
                    lsts = [item for item in lst]
                    if self.check_filename:
                        if not self.check_data_scene_exist(lst[1]):
                            lists.append(lsts[-1])
                    else:
                        lists.append(lsts[-1])
            return lists

        if self.cache_dir is not None:
            cache_dir = self.cache_dir
        else:
            cache_dir = os.path.join(os.getcwd(), 'cache')
        if cache_file:
            cache_file_path = os.path.join(cache_dir, 'Sentinel_Scene_Cache.csv')
            if os.path.exists(cache_file_path) and os.path.isfile(cache_file_path):
                self.scenes_download = read_lists_from_file(cache_file_path)
                return 'success'
        if isinstance(query_name, str):
            query_name = [query_name]
        wb = load_workbook(excel_path)
        sheet = wb[wb.sheetnames[0]]
        # 获取工作表的所有列名称
        column_index = 2  # 第二列的索引为2
        # 读取指定列的数据
        result_list = []
        scene_url_list = []
        pbar = tqdm(total=sheet.max_row - 1, desc='Searching ', unit='景', initial=0)
        for row in sheet.iter_rows(min_row=2, min_col=column_index, max_col=column_index, values_only=True):
            tag = False
            retries = 0
            query_list = query_name.copy()
            query_list.append(row[0])
            while not tag:
                # noinspection PyBroadException
                try:
                    if retries >= self.max_retries:
                        self.handle_error(f"Max retries exceeded. Failed to send request.")
                    self.search_scene(query_name=query_list, start_date=start_date,
                                      end_date=end_date,
                                      collection=collection, area_type=area_type,
                                      coordinates=coordinates,
                                      cloud_min=cloud_min, cloud_max=cloud_max, orderby_option=orderby_option,
                                      orderby_direction=orderby_direction,
                                      starting_number=starting_number, max_results=max_results,
                                      count=count,
                                      validate_url=False, quick_look=False, choose_min_cloud=True)
                    tag = True
                except Exception:
                    retries += 1
                    self.authenticate()

            result_list.append(self.download_scene_info[0] + self.scenes_download)
            scene_url_list.append(self.scenes_download[0])
            pbar.update(1)
        pbar.close()
        self.scenes_download = scene_url_list
        if cache_file:
            cache_file_path = os.path.join(cache_dir, 'Sentinel_Scene_Cache.csv')
            if not os.path.exists(os.path.dirname(cache_file_path)):
                safe_make_dir(os.path.dirname(cache_file_path))
            return write_lists_to_file(result_list, cache_file_path)
        else:
            return 'success'

def shp_coordinates(input_shp):

    df = gpd.read_file(input_shp)

    geom = df['geometry'][0]
    return list(geom.exterior.coords)


if __name__ == "__main__":

    from tqdm import tqdm
    import numpy as np


    # 注册账号 https://dataspace.copernicus.eu/

    # username = 'han_ifrit@sina.com'
    # password = 'R.hsQ&Fkyy-qY7L'

    username = "gloryFading@protonmail.com"
    password = "7OnlyDayDream."

    date_range = np.arange(np.datetime64('2022-08-31'), np.datetime64('2022-09-01'), np.timedelta64(30, 'D'))
    # date_range = np.arange(np.datetime64('2022-08-12'), np.datetime64('2022-08-29'), np.timedelta64(30, 'D'))
    date_range = np.insert(date_range, len(date_range), np.datetime64('2022-09-01'))

    out_dir = r'G:\Rsdata\Sentinel-2\L2A\2022-09-'
    os.makedirs(out_dir, exist_ok=True)



    for i in range(len(date_range)-1):

        start_date = date_range[i].astype(str)
        end_date = date_range[i+1].astype(str)



        sentinel_downloader = SentinelDataDownloader(username=username,
                                                     password=password,
                                                     download_path="sentinel-2", enable_processbar=True,
                                                     enable_logging=True, log_level=logging.INFO, max_workers=4,
                                                     proxies=None)

        coordinates = shp_coordinates(r'SatelliteDataUtils/resource/s2_shandong.shp')

        sentinel_downloader.search_scene(start_date=start_date,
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
        print(f'{nImages} images found')

        for idx, url in enumerate(urls):
            print(f'{idx+1} / {nImages}, {start_date} to {end_date}')
            
            # 从download_scene_info中获取产品名称，而不是从URL中提取
            scene_name = None
            if idx < len(sentinel_downloader.download_scene_info):
                scene_info = sentinel_downloader.download_scene_info[idx]
                if len(scene_info) >= 2:
                    scene_name = scene_info[1]  # 产品名称在第二个位置
                    # 如果产品名称以.SAFE结尾，去掉这个后缀
                    if scene_name.endswith('.SAFE'):
                        scene_name = scene_name[:-5]  # 去掉.SAFE后缀
                    print(f'DEBUG: Product ID = {scene_info[0]}')
                    print(f'DEBUG: Product Name (original) = {scene_info[1]}')
                    print(f'DEBUG: Product Name (cleaned) = {scene_name}')
            
            print(f'DEBUG: URL = {url}')
            print(f'DEBUG: Scene name from scene_info = {scene_name}')
            
            if scene_name:
                exists = sentinel_downloader.check_scene_exists_in_directory(scene_name, out_dir)
                print(f'DEBUG: Scene exists check = {exists}')
                
                if exists:
                    print(f'Scene {scene_name} already exists in {out_dir}, skipping download.')
                    continue
                else:
                    print(f'Scene {scene_name} does not exist, will download.')
            else:
                print(f'DEBUG: Could not get scene name from scene_info, will download anyway.')
            
            # 如果不存在，则下载
            sentinel_downloader.download_data_stream(url, out_dir, decompress=False)