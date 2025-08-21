from fastapi import APIRouter
from service.controllers.sentinel_controller import SentinelController

class SentinelRouter:
    def __init__(self, thread_mapping: dict, enable_runtime_check: bool = False, test_pipeline: bool = False):
        self.router = APIRouter()
        self.controller = SentinelController(thread_mapping, enable_runtime_check, test_pipeline)

        # 定义路由
        self.router.post("/create")(self.create_sentinel_data_pipeline)
        self.router.get("/status/{pipeline_id}")(self.get_sentinel_data_pipeline)
        self.router.delete("/del/{pipeline_id}")(self.delete_sentinel_data_pipeline)

    async def create_sentinel_data_pipeline(self, config: dict):
        """
        创建一个新的 Sentinel 数据处理流水线实例。
        """
        res = await self.controller.create_data_pipeline(config)
        return res

    async def get_sentinel_data_pipeline(self, pipeline_id: str):
        """
        获取特定 Sentinel 数据处理流水线实例的详细信息。
        """
        res = await self.controller.get_data_pipeline(pipeline_id)
        return res

    async def delete_sentinel_data_pipeline(self, pipeline_id: str):
        """
        删除特定 Sentinel 数据处理流水线实例。
        """
        res = await self.controller.delete_data_pipeline(pipeline_id)
        return res
