from fastapi import FastAPI
import os
import sys
# 获取父级目录路径，并添加到 sys.path 中
grandparent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(grandparent_dir)
from routers.base_router import base_router
from routers.landsat_router import LandsatRouter
from routers.sentinel_router import SentinelRouter
from routers.modis_router import ModisRouter
from routers.custom_router import customRouter
# 添加跨域中间件示例
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
app = FastAPI()
app.include_router(base_router)
enable_runtime_check = False
test_pipeline = False
thread_mapping = {}
# 初始化 Landsat 控制器实例
landsat_router = LandsatRouter(thread_mapping, enable_runtime_check, test_pipeline)
# 初始化 Sentinel 控制器实例
sentinel_router = SentinelRouter(thread_mapping, enable_runtime_check, test_pipeline)
# 初始化 Modis 控制器实例
modis_router = ModisRouter(thread_mapping, enable_runtime_check, test_pipeline)
# 初始化 Custom 控制器实例
custom_router = customRouter(thread_mapping, enable_runtime_check, test_pipeline)

app.include_router(custom_router.router, prefix="/custom")
app.include_router(landsat_router.router, prefix="/landsat")
app.include_router(sentinel_router.router, prefix="/sentinel")
app.include_router(modis_router.router, prefix="/modis")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
