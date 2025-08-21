# 导入必要的模块和类
from typing import Any, Dict
from fastapi import HTTPException
from abc import ABC, abstractmethod
from threading import Thread
import random
from datetime import datetime
import uuid
MAX_THREAD_NUM = 10  # 最大线程数


class baseController(ABC):
    def __init__(self, thread_mapping: dict, enable_runtime_check: bool = False):
        # 创建一个线程映射，用于存储线程 ID 和 DataPipeline 对象之间的映射关系
        self.thread_mapping = thread_mapping
        self.enable_runtime_check = enable_runtime_check

    # 定义基础控制器函数
    @staticmethod
    def health_check() -> dict:
        """
        健康检查控制器函数，用于检查应用程序的运行状态。
        """
        return {"status": "OK"}

    @abstractmethod
    def valid_config(self, config):
        return {}

    @abstractmethod
    def execute_pipeline(self, config: dict, pipeline_id: str, cur_time_str: str) -> None:
        """
        执行数据处理流水线。
        """
        pass

    @abstractmethod
    async def runtime_test(self, config: dict) -> None:
        """
        运行时测试函数，用于测试数据处理流水线的是否正常初始化状态。
        """
        pass

    async def create_data_pipeline(self, config: dict) -> dict:
        """
        启动 数据处理流水线并返回进程 ID。
        """
        pipeline_id = None
        if 'taskId' in config:
            pipeline_id = config['taskId']
            config['pipeline_id'] = pipeline_id
            del config['taskId']
        if 'pipeline_id' in config:
            pipeline_id = config['pipeline_id']

        if isinstance(pipeline_id, int):
            pipeline_id = str(pipeline_id)
        validated_config = self.valid_config(config)
        # 运行时测试, 验证用户提供的账户信息是否正确, 对性能要求较高的服务可以考虑关闭
        if self.enable_runtime_check:
            await self.runtime_test(validated_config)
        if len(self.thread_mapping) >= MAX_THREAD_NUM:
            raise HTTPException(status_code=400, detail="The number of threads has reached the upper limit,"
                                                        "please wait some threads to finish and try again.")
        if pipeline_id is None:
            while True:
                # 生成一个随机的进程 ID
                pipeline_id = uuid.uuid4().hex
                if pipeline_id not in self.thread_mapping:
                    break
        if pipeline_id in self.thread_mapping:
            raise HTTPException(status_code=400, detail='pipeline_id already exists.')
        cur_time_str = datetime.now().strftime('%Y%m%dT%H%M%S')
        # 创建一个新的进程，执行 Sentinel 数据处理流水线
        p = Thread(target=self.execute_pipeline, args=(validated_config, pipeline_id, cur_time_str))
        p.start()
        if self.enable_runtime_check:
            msg = "Successfully started the pipeline."
        else:
            msg = ("Considering server response time, "
                   "please wait a few seconds and use the get status method to check the status of the pipeline.")
        return {"pipeline_id": pipeline_id, "time_str": cur_time_str, "msg": msg}

    async def get_data_pipeline(self, pipeline_id: str) -> dict:
        """
        获取特定数据处理流水线实例的详细信息。
        """
        # 根据进程 ID 找到对应的 DataPipeline 对象
        pipeline = self.thread_mapping.get(pipeline_id)
        if pipeline is None:
            raise HTTPException(status_code=400, detail="Thread not found.")
        # 调用 DataPipeline 对象的方法获取执行状态
        status = pipeline.get_status()
        return {"pipeline_id": pipeline_id, "status": status}

    async def delete_data_pipeline(self, pipeline_id: str) -> dict:
        """
        删除特定数据处理流水线实例。
        """
        # 根据进程 ID 找到对应的 DataPipeline 对象
        pipeline = self.thread_mapping.get(pipeline_id)
        if pipeline is None:
            raise HTTPException(status_code=400, detail="Thread not found.")

        # 调用 DataPipeline 对象的方法获取执行状态
        pipeline.stop_pipeline()
        return {"pipeline_id": pipeline_id,
                "msg": "Successfully stopped the pipeline, please wait for the remaining task to finish."}
