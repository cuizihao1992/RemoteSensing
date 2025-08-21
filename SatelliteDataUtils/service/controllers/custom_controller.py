import asyncio
import os.path
import time
from fastapi import HTTPException
import random
from SatelliteDataUtils.CustomDataPipeline import CustomDataPipeline
import yaml
from datetime import datetime
from service.controllers.base_controller import baseController


class CustomController(baseController):
    def __init__(self, thread_mapping: dict, enable_runtime_check: bool = False, test_pipeline: bool = False):
        super().__init__(thread_mapping, enable_runtime_check)
        self.test_pipeline = test_pipeline
        # 加载默认的 Custom 数据处理流水线配置
        self.default_pipeline_config = self.load_api_default_config()

    @staticmethod
    def load_api_default_config(file_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), "cfg",
                                                       "custom_cfg.yaml"), encoding="utf-8"):
        with open(file_path, 'r', encoding=encoding) as config_file:
            return yaml.safe_load(config_file)

    async def runtime_test(self, config: dict) -> None:
        """
        运行时测试函数，用于测试数据处理流水线的是否正常初始化状态。
        """
        pass

    def valid_config(self, config):
        validated_config = {}
        # 基于已有的文件路径
        validated_config.update(self.default_pipeline_config['utils'])
        validated_config.update(self.default_pipeline_config['log'])
        validated_config.update(self.default_pipeline_config['convert_module'])
        validated_config.update(self.default_pipeline_config['postgresql'])
        validated_config.update(self.default_pipeline_config['upload_module'])
        validated_config['pipeline_id'] = config['pipeline_id']
        if 'productKey' not in config:
            raise HTTPException(status_code=400, detail="param: productKey is required.")
        validated_config['product_key'] = config['productKey']
        if 'dataPath' not in config:
            raise HTTPException(status_code=400, detail="param: dataPath is required.")
        validated_config['convert_input_data'] = config['dataPath']
        return validated_config

    def execute_pipeline(self, config: dict, pipeline_id: str, cur_time_str: str) -> None:
        """
        异步执行 Custom 数据处理流水线。
        """
        config['log_filename'] = f'Custom_{pipeline_id}_{cur_time_str}.log'
        # 创建 CustomDataPipeline 对象
        pipeline = CustomDataPipeline(**config)
        self.thread_mapping[pipeline_id] = pipeline
        # 执行 Custom 数据处理流水线
        if self.test_pipeline:
            pass
        else:
            pipeline.data_pipeline()
        time.sleep(10)
        # 完成后移除进程 ID
        del self.thread_mapping[pipeline_id]
