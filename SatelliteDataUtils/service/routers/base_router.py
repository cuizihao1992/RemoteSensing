from fastapi import APIRouter, Query
from service.controllers.history_controller import list_import_history, get_history_log_file
from typing import Optional

# 创建一个名为 base_router 的 APIRouter 实例
base_router = APIRouter()


# 定义基础路由和对应的处理函数
@base_router.get("/health")
async def health_check():
    return {"status": "OK"}


@base_router.get("/version")
async def get_version():
    return {"version": "1.0.0"}


@base_router.get("/history/list")
async def get_import_history(data_type: Optional[str] = Query(None, description="数据类型，例如 'landsat'"),
                             pipeline_id: Optional[str] = Query(None, description="入库任务ID"),
                             date: Optional[str] = Query(None, description="执行日期时间, 格式为 'yyyymmddThhmmss'"),
                             days: Optional[int] = Query(None, description="查询最近几天的日志"),
                             page: Optional[int] = Query(None, description="页码"),
                             page_size: Optional[int] = Query(None, description="每页显示的记录数")
                             ):
    return await list_import_history(data_type, pipeline_id, date, days, page, page_size)


@base_router.get("/history/{log_file_name}")
async def get_log_file(log_file_name: str):
    return await get_history_log_file(log_file_name)


@base_router.get("/history/preview/{log_file_name}")
async def get_log_file(log_file_name: str):
    return await get_history_log_file(log_file_name, preview=True)
