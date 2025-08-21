import asyncio
import time
import os
from fastapi import HTTPException
import random
from SatelliteDataUtils.LandsatDataPipeline import LandsatDataPipeline
from SatelliteDataUtils.LandsatDataPipeline import LandsatDataDownloader
import yaml
from datetime import datetime
from service.controllers.base_controller import baseController


class LandsatController(baseController):
    def __init__(self, thread_mapping: dict, enable_runtime_check: bool = False, test_pipeline: bool = False):
        super().__init__(thread_mapping, enable_runtime_check)
        self.test_pipeline = test_pipeline
        # 加载默认的 Landsat 数据处理流水线配置
        self.default_pipeline_config = self.load_api_default_config()
        self.required_keys = ['dataset_name', 'start_date', 'end_date', 'spatial_filter_type',
                              'cloud_min', 'cloud_max', 'unknown_cloud', 'sort_direction', 'starting_number',
                              'max_results']

    @staticmethod
    def load_api_default_config(file_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), "cfg",
                                                       "landsat_cfg.yaml"), encoding="utf-8"):
        with open(file_path, 'r', encoding=encoding) as config_file:
            return yaml.safe_load(config_file)

    async def runtime_test(self, config: dict) -> None:
        """
        运行时测试函数，用于测试 Landsat 数据处理流水线的是否正常初始化状态。
        """
        # 创建 LandsatDataPipeline 对象
        try:
            test_config = {'username': config['username'], 'password': config['password'],
                           'enable_logging': False, 'proxies': config['proxies']}
            LandsatDataDownloader(**test_config)
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    def valid_config(self, config):
        validated_config = {}
        # 基于已有的文件路径
        if 'base_downloaded_scene' in config and 'base_downloaded_path' in config:
            validated_config.update(self.default_pipeline_config['utils'])
            validated_config.update(self.default_pipeline_config['log'])
            validated_config.update(self.default_pipeline_config['download_module'])
            validated_config.update(self.default_pipeline_config['convert_module'])
            validated_config.update(self.default_pipeline_config['postgresql'])
            validated_config.update(self.default_pipeline_config['upload_module'])
            validated_config['base_downloaded_scene'] = config['base_downloaded_scene']
            validated_config['base_downloaded_path'] = config['base_downloaded_path']
            return validated_config
        def date_format(date_str):
            """
            将日期字符串转换为标准格式 'YYYY-MM-DDTHH:MM:SS'
            Change date string to standard format 'YYYY-MM-DDTHH:MM:SS'
            :param date_str: 日期字符串 date string
            :return:  标准格式的日期字符串 standard format date string
            """
            # 尝试解析日期字符串
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            # 如果解析成功，补齐时间部分为'00:00:00'并返回
            return dt.strftime('%Y-%m-%dT00:00:00')

        if 'search_scene' not in config:
            raise HTTPException(status_code=400, detail="search_scene is required in config.")
        search_scene = config['search_scene']
        # 检查是否包含必需的键值对

        for key in self.required_keys:
            if key not in search_scene:
                raise HTTPException(status_code=400, detail=f"{key} is required in search_scene.")

        # 检查 dataset_name 是否是字符串或字符串列表
        if 'dataset_name' in search_scene:
            dataset_name = search_scene['dataset_name']
            if not isinstance(dataset_name, str):
                raise HTTPException(status_code=400, detail="dataset_name must be a string.")

        # 检查 start_date 和 end_date 是否符合日期格式
        date_keys = ['start_date', 'end_date']
        for key in date_keys:
            if key in search_scene:
                date_value = search_scene[key]
                try:
                    date_format(date_value)
                except ValueError:
                    raise HTTPException(status_code=400,
                                        detail=f"{key} must be in the format YYYY-MM-DD.")
        # 检查 spatial_filter_type 是否是字符串且为 mbr 或 geojson
        if 'spatial_filter_type' in search_scene:
            spatial_filter_type = search_scene['spatial_filter_type']
            if not isinstance(spatial_filter_type, str) or spatial_filter_type not in ['mbr', 'geojson']:
                raise HTTPException(status_code=400, detail="spatial_filter_type must be either 'mbr' or 'geojson'.")

        # 检查 bbox 是否符合要求
        if 'bbox' in search_scene:
            bbox = search_scene['bbox']
            if search_scene['spatial_filter_type'] == 'mbr':
                if not bbox:
                    raise HTTPException(status_code=400, detail="bbox cannot be null.")
                if not isinstance(bbox, list) or len(bbox) != 4:
                    raise HTTPException(status_code=400, detail="bbox must be a list of four numbers"
                                                                "e.g. [3,73,53,135].")
        if 'geojson' in search_scene:
            geojson = search_scene['geojson']
            if search_scene['spatial_filter_type'] == 'geojson':
                if not geojson:
                    raise HTTPException(status_code=400, detail="geojson cannot be null.")
                if not isinstance(geojson, dict):
                    raise HTTPException(status_code=400, detail="geojson must be a dictionary.")

        # 检查 cloud_min 和 cloud_max 是否为数字
        cloud_keys = ['cloud_min', 'cloud_max']
        for key in cloud_keys:
            if key in search_scene:
                cloud_value = search_scene[key]
                if not isinstance(cloud_value, (int, float)):
                    raise HTTPException(status_code=400, detail=f"{key} must be a number.")

        # 检查 unknown_cloud 是否是bool
        if 'unknown_cloud' in search_scene:
            unknown_cloud = search_scene['unknown_cloud']
            if not isinstance(unknown_cloud, bool):
                raise HTTPException(status_code=400,
                                    detail=f"unknown_cloud must be a boolean.")

        # 检查 sort_direction 是否为 asc 或 desc
        if 'sort_direction' in search_scene:
            sort_direction = search_scene['sort_direction']
            if not isinstance(sort_direction, str) or sort_direction not in ['asc', 'desc']:
                raise HTTPException(status_code=400, detail="sort_direction must be either 'asc' or 'desc'.")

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

        validated_config = {
            'dataset_name': search_scene['dataset_name'],
            'start_date': search_scene['start_date'],
            'end_date': search_scene['end_date'],
            'spatial_filter_type': search_scene['spatial_filter_type'],
            'cloud_min': search_scene['cloud_min'],
            'cloud_max': search_scene['cloud_max'],
            'unknown_cloud': search_scene['unknown_cloud'],
            'sort_direction': search_scene['sort_direction'],
            'starting_number': search_scene['starting_number'],
            'max_results': search_scene['max_results'],
        }
        if 'bbox' in search_scene and search_scene['spatial_filter_type'] == 'mbr':
            validated_config['bbox'] = search_scene['bbox']
        if 'geojson' in search_scene and search_scene['spatial_filter_type'] == 'geojson':
            validated_config['geojson'] = search_scene['geojson']
        validated_config.update(self.default_pipeline_config['utils'])
        validated_config.update(self.default_pipeline_config['log'])
        validated_config.update(self.default_pipeline_config['download_module'])
        validated_config.update(self.default_pipeline_config['convert_module'])
        validated_config.update(self.default_pipeline_config['postgresql'])
        validated_config.update(self.default_pipeline_config['upload_module'])
        if 'filename_filter' in config:
            validated_config['filename_filter'] = config['filename_filter']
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
        validated_config['username'] = config['username']
        validated_config['password'] = config['password']
        return validated_config

    def execute_pipeline(self, config: dict, pipeline_id: str, cur_time_str: str) -> None:
        """
        异步执行 Landsat 数据处理流水线。
        """
        config['log_filename'] = f'landsat_{pipeline_id}_{cur_time_str}.log'
        # 创建 LandsatDataPipeline 对象
        pipeline = LandsatDataPipeline(**config)
        self.thread_mapping[pipeline_id] = pipeline
        # 执行 Landsat 数据处理流水线
        if self.test_pipeline:
            pipeline.test_pipeline()
        else:
            pipeline.data_pipeline()
        time.sleep(10)
        # 完成后移除进程 ID
        del self.thread_mapping[pipeline_id]
