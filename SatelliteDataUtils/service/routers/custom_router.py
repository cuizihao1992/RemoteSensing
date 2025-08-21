from fastapi import APIRouter
from service.controllers.custom_controller import CustomController

class customRouter:
    def __init__(self, thread_mapping: dict, enable_runtime_check: bool = False, test_pipeline: bool = False):
        self.router = APIRouter()
        self.controller = CustomController(thread_mapping, enable_runtime_check, test_pipeline)

        # 定义路由
        self.router.post("/create")(self.create_custom_data_pipeline)
        self.router.get("/status/{pipeline_id}")(self.get_custom_data_pipeline)
        self.router.delete("/del/{pipeline_id}")(self.delete_custom_data_pipeline)

    async def create_custom_data_pipeline(self, config: dict):
        """
        创建一个新的 custom 数据处理流水线实例。
        """
        return await self.controller.create_data_pipeline(config)

    async def get_custom_data_pipeline(self, pipeline_id: str):
        """
        获取特定 custom 数据处理流水线实例的详细信息。
        """
        return await self.controller.get_data_pipeline(pipeline_id)

    async def delete_custom_data_pipeline(self, pipeline_id: str):
        """
        删除特定 custom 数据处理流水线实例。
        """
        return await self.controller.delete_data_pipeline(pipeline_id)

