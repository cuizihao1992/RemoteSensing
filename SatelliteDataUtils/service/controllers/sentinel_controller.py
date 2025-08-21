import asyncio
import time
import os
from fastapi import FastAPI, HTTPException, Depends
from threading import Thread
import random
from SatelliteDataUtils.SentinelDataPipeline import SentinelDataPipeline
from SatelliteDataUtils.SentinelDataPipeline import SentinelDataDownloader
import yaml
from datetime import datetime
from service.controllers.base_controller import baseController


class SentinelController(baseController):
    def __init__(self, thread_mapping: dict, enable_runtime_check: bool = False, test_pipeline: bool = False):
        super().__init__(thread_mapping, enable_runtime_check)
        # 加载默认的 Sentinel 数据处理流水线配置
        self.default_pipeline_config = self.load_api_default_config()
        self.test_pipeline = test_pipeline
        self.collections = ["SENTINEL-2"]
        self.orderby_options = ["ContentDate/Start", "ContentDate/End",
                                "PublicationDate", "ModificationDate"]
        self.expand_options = ['Attributes', 'Assets']
        self.required_keys = ['query_name', 'collection', 'start_date', 'end_date', 'area_type',
                              'cloud_min', 'cloud_max', 'orderby_option', 'orderby_direction', 'starting_number',
                              'max_results',
                              'count', 'expand']

    @staticmethod
    def load_api_default_config(file_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), "cfg",
                                                       "sentinel_cfg.yaml"), encoding="utf-8"):
        with open(file_path, 'r', encoding=encoding) as config_file:
            return yaml.safe_load(config_file)

    async def runtime_test(self, config: dict) -> None:
        """
        运行时测试函数，用于测试 Sentinel 数据处理流水线的是否正常初始化状态。
        """
        # 创建 SentinelDataPipeline 对象
        try:
            test_config = {'username': config['username'], 'password': config['password'],
                           'enable_logging': False, 'proxies': config['proxies']}
            SentinelDataDownloader(**test_config)
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    def valid_config(self, config):
        def date_format(date_str):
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
                    raise ValueError("Invalid date format.")

        if 'search_scene' not in config:
            raise HTTPException(status_code=400, detail="search_scene is required in config.")
        search_scene = config['search_scene']
        # 检查是否包含必需的键值对

        for key in self.required_keys:
            if key not in search_scene:
                raise HTTPException(status_code=400, detail=f"{key} is required in search_scene.")

        # 检查 query_name 是否是字符串或字符串列表
        if 'query_name' in search_scene:
            query_name = search_scene['query_name']
            if not isinstance(query_name, (str, list)):
                raise HTTPException(status_code=400, detail="query_name must be a string or a list of strings.")
            if isinstance(query_name, list):
                for name in query_name:
                    if not isinstance(name, str):
                        raise HTTPException(status_code=400, detail="query_name must be a string or a list of strings.")

        # 检查 collection 是否是字符串
        if 'collection' in search_scene:
            collection = search_scene['collection']
            if not isinstance(collection, str):
                raise HTTPException(status_code=400, detail="collection must be a string.")
            if collection not in self.collections:
                raise HTTPException(status_code=400, detail=f"collection must be one of {self.collections}.")

        # 检查 start_date 和 end_date 是否符合日期格式
        date_keys = ['start_date', 'end_date']
        for key in date_keys:
            if key in search_scene:
                date_value = search_scene[key]
                try:
                    date_format(date_value)
                except ValueError:
                    raise HTTPException(status_code=400,
                                        detail=f"{key} must be in the format YYYY-MM-DD or YYYY-MM-DD HH:MM:SS.")
        # 检查 area_type 是否是字符串且为 point 或 polygon
        if 'area_type' in search_scene:
            area_type = search_scene['area_type']
            if not isinstance(area_type, str) or area_type not in ['point', 'polygon']:
                raise HTTPException(status_code=400, detail="area_type must be either 'point' or 'polygon'.")
        # 检查 coordinates 是否符合要求
        if 'coordinates' in search_scene:
            coordinates = search_scene['coordinates']
            if not coordinates:
                raise HTTPException(status_code=400, detail="coordinates cannot be null.")
            if search_scene['area_type'] == 'point':
                if not isinstance(coordinates, list) or len(coordinates) != 2:
                    raise HTTPException(status_code=400, detail="coordinates must be a list of two numbers for point"
                                                                "e.g. [100,30].")
            elif search_scene['area_type'] == 'polygon':
                if not isinstance(coordinates, list):
                    raise HTTPException(status_code=400, detail="coordinates must be a list for polygon"
                                                                "e.g. [[180,0],[0,90],[-180,0],[0,-90]].")
                for point in coordinates:
                    if not isinstance(point, list) or len(point) != 2:
                        raise HTTPException(status_code=400, detail="coordinates must be a list of points for polygon "
                                                                    "e.g. [[180,0],[0,90],[-180,0],[0,-90]].")

        # 检查 cloud_min 和 cloud_max 是否为数字
        cloud_keys = ['cloud_min', 'cloud_max']
        for key in cloud_keys:
            if key in search_scene:
                cloud_value = search_scene[key]
                if not isinstance(cloud_value, (int, float)):
                    raise HTTPException(status_code=400, detail=f"{key} must be a number.")

        # 检查 orderby_option 是否是字符串，并且是否在指定的选项列表中
        if 'orderby_option' in search_scene:
            orderby_option = search_scene['orderby_option']
            if not isinstance(orderby_option, str) or orderby_option not in self.orderby_options:
                raise HTTPException(status_code=400,
                                    detail=f"orderby_option must be a string and one of {self.orderby_options}.")

        # 检查 orderby_direction 是否为 asc 或 desc
        if 'orderby_direction' in search_scene:
            orderby_direction = search_scene['orderby_direction']
            if not isinstance(orderby_direction, str) or orderby_direction not in ['asc', 'desc']:
                raise HTTPException(status_code=400, detail="orderby_direction must be either 'asc' or 'desc'.")

        # 检查 starting_number 是否为非负整数
        if 'starting_number' in search_scene:
            starting_number = search_scene['starting_number']
            if not isinstance(starting_number, int) or starting_number < 0:
                raise HTTPException(status_code=400, detail="starting_number must be a non-negative integer.")

        # 检查 max_results 是否为正整数
        if 'max_results' in search_scene:
            max_results = search_scene['max_results']
            if not isinstance(max_results, int) or max_results <= 0:
                raise HTTPException(status_code=400, detail="max_results must be a positive integer.")
            if max_results > 1000:
                raise HTTPException(status_code=400, detail="max_results must be less than or equal to 1000.")

        # 检查 count 是否为布尔值
        if 'count' in search_scene:
            count = search_scene['count']
            if not isinstance(count, bool):
                raise HTTPException(status_code=400, detail="count must be a boolean value.")

        # 检查 expand 是否为字符串，并且是否在指定的选项列表中，或者为 null
        if 'expand' in search_scene:
            expand = search_scene['expand']
            if expand is not None and expand not in self.expand_options:
                raise HTTPException(status_code=400, detail=f"expand must be one of {self.expand_options} or null.")

        if 'username' in config:
            username = config['username']
            if not isinstance(username, str):
                raise HTTPException(status_code=400, detail="username must be a string.")
        else:
            raise HTTPException(status_code=400, detail="username is required in config.")

        if 'password' in config:
            password = config['password']
            if not isinstance(password, str):
                raise HTTPException(status_code=400, detail="password must be a string.")
        else:
            raise HTTPException(status_code=400, detail="password is required in config.")

        validated_config = {
            'query_name': search_scene['query_name'],
            'collection': search_scene['collection'],
            'start_date': search_scene['start_date'],
            'end_date': search_scene['end_date'],
            'area_type': search_scene['area_type'],
            'cloud_min': search_scene['cloud_min'],
            'cloud_max': search_scene['cloud_max'],
            'orderby_option': search_scene['orderby_option'],
            'orderby_direction': search_scene['orderby_direction'],
            'starting_number': search_scene['starting_number'],
            'max_results': search_scene['max_results'],
        }
        validated_config.update(self.default_pipeline_config['utils'])
        validated_config.update(self.default_pipeline_config['log'])
        validated_config.update(self.default_pipeline_config['download_module'])
        validated_config.update(self.default_pipeline_config['convert_module'])
        validated_config.update(self.default_pipeline_config['postgresql'])
        validated_config.update(self.default_pipeline_config['upload_module'])
        validated_config['username'] = config['username']
        validated_config['password'] = config['password']

        return validated_config

    def execute_pipeline(self, config: dict, pipeline_id: str, cur_time_str: str) -> None:
        """
        异步执行 Sentinel 数据处理流水线。
        """
        config['log_filename'] = f'sentinel_{pipeline_id}_{cur_time_str}.log'
        # 创建 SentinelDataPipeline 对象
        pipeline = SentinelDataPipeline(**config)
        self.thread_mapping[pipeline_id] = pipeline
        # 执行 Sentinel 数据处理流水线
        if self.test_pipeline:
            pipeline.test_pipeline()
        else:
            pipeline.data_pipeline()
        time.sleep(10)
        # 完成后移除进程 ID
        del self.thread_mapping[pipeline_id]

