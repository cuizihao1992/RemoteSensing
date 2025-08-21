# MODIS数据下载器使用指南

## 📋 概述

`MODISDataDownloader` 是一个基于 `earthaccess` 库的 MODIS 卫星数据下载器，参考了 `SentinelDataDownloader` 的设计模式，提供了完整的 MODIS 数据搜索和下载功能。

## 🚀 主要特性

- ✅ **多种下载方式**: 支持 Earth Access 直接下载和自定义多线程下载
- ✅ **灵活搜索**: 支持按时间、空间、数据集类型等条件搜索
- ✅ **进度显示**: 内置进度条显示下载进度
- ✅ **错误处理**: 完善的错误处理和重试机制
- ✅ **日志记录**: 详细的日志记录功能
- ✅ **代理支持**: 支持 HTTP/HTTPS 代理配置

## 📦 依赖安装

```bash
# 安装 earthaccess
pip install earthaccess

# 安装其他依赖
pip install requests tqdm geopandas numpy
```

## 🔧 基本使用

### 1. 简单使用示例

```python
from SatelliteDataUtils.Downloader.MODISDataDownloader import MODISDataDownloader

# 创建下载器实例
modis_downloader = MODISDataDownloader(
    username="your_username",  # NASA Earthdata用户名
    password="your_password",  # NASA Earthdata密码
    download_path="./modis_data",
    enable_logging=True
)

# 搜索并下载数据
result = modis_downloader.search_and_download(
    short_name="MOD13A1",  # 植被指数数据
    start_date="2022-08-12",
    end_date="2022-08-29",
    bounding_box=[114.5, 34.5, 122.5, 38.5],  # 山东省边界框
    use_earthaccess=True,  # 使用Earth Access下载
    threads=4,
    decompress=False  # 不解压缩
)
```

### 2. 分步使用示例

```python
# 1. 创建下载器
modis_downloader = MODISDataDownloader(
    download_path="./modis_data",
    enable_logging=True
)

# 2. 搜索场景
search_result = modis_downloader.search_scene(
    short_name="MOD13A1",
    start_date="2022-08-12",
    end_date="2022-08-29",
    bounding_box=[114.5, 34.5, 122.5, 38.5],
    count=10
)

# 3. 下载数据
if search_result:
    # 方式1: 使用Earth Access下载
    result = modis_downloader.download_using_earthaccess(
        destination="./modis_data",
        threads=4
    )
    
    # 方式2: 使用自定义多线程下载
    result = modis_downloader.download_data_multi_thread(
        decompress=False
    )
```

## 📊 支持的数据集

### 主要MODIS产品

| 产品名称 | 描述 | 空间分辨率 | 时间分辨率 |
|---------|------|-----------|-----------|
| MOD13A1 | 植被指数 | 500m | 16天 |
| MOD13A2 | 植被指数 | 1km | 16天 |
| MOD13Q1 | 植被指数 | 250m | 16天 |
| MOD09A1 | 地表反射率 | 500m | 8天 |
| MOD11A1 | 地表温度 | 1km | 日 |
| MOD15A2H | 叶面积指数 | 500m | 8天 |
| MCD12Q1 | 土地覆盖 | 500m | 年 |

### 完整数据集列表

```python
collections = [
    "MOD09A1", "MOD09GA", "MOD09GQ", "MOD09Q1", "MOD11A1", "MOD11A2", 
    "MOD13A1", "MOD13A2", "MOD13Q1", "MOD14A1", "MOD14A2", "MOD15A2H",
    "MOD16A2", "MOD17A2H", "MOD21A1D", "MOD21A1N", "MOD21A2", "MOD44B",
    "MCD12Q1", "MCD15A2H", "MCD19A1", "MCD19A2", "MCD43A1", "MCD43A2",
    "MCD43A3", "MCD43A4", "MCD64A1", "MYD09A1", "MYD09GA", "MYD09GQ",
    "MYD09Q1", "MYD11A1", "MYD11A2", "MYD13A1", "MYD13A2", "MYD13Q1",
    "MYD14A1", "MYD14A2", "MYD15A2H", "MYD16A2", "MYD17A2H", "MYD21A1D",
    "MYD21A1N", "MYD21A2", "MYD44B"
]
```

## 🔍 搜索参数说明

### 基本参数

- `short_name`: 数据集短名称（必需）
- `start_date`: 开始日期，格式 'YYYY-MM-DD'
- `end_date`: 结束日期，格式 'YYYY-MM-DD'
- `bounding_box`: 边界框 [min_lon, min_lat, max_lon, max_lat]
- `count`: 最大结果数量（默认1000）

### 高级参数

- `version`: 数据版本
- `cloud_cover_min`: 最小云量覆盖
- `cloud_cover_max`: 最大云量覆盖
- `day_night_flag`: 昼夜标志
- `collection_concept_id`: 集合概念ID

## 📥 下载方式

### 1. Earth Access 下载（推荐）

```python
# 使用Earth Access直接下载
result = modis_downloader.download_using_earthaccess(
    destination="./modis_data",
    threads=4
)
```

**优点:**
- 自动处理认证
- 内置重试机制
- 支持断点续传
- 更稳定可靠

### 2. 自定义多线程下载

```python
# 使用自定义下载器
result = modis_downloader.download_data_multi_thread(
    decompress=False,
    max_retries=5
)
```

**优点:**
- 更灵活的配置
- 自定义进度显示
- 可控制解压缩

## 🌐 代理配置

```python
# 配置代理
proxies = {
    "http": "http://127.0.0.1:7890",
    "https": "http://127.0.0.1:7890"
}

modis_downloader = MODISDataDownloader(
    proxies=proxies,
    download_path="./modis_data"
)
```

## 🔧 高级配置

### 日志配置

```python
modis_downloader = MODISDataDownloader(
    enable_logging=True,
    log_filename="modis_download.log",
    log_level=logging.INFO
)
```

### 线程配置

```python
modis_downloader = MODISDataDownloader(
    max_workers=8,  # 最大工作线程数
    download_path="./modis_data"
)
```

## 📝 完整示例

### 示例1: 下载山东省植被指数数据

```python
import os
from SatelliteDataUtils.Downloader.MODISDataDownloader import MODISDataDownloader

# 配置参数
username = "your_username"
password = "your_password"
short_name = "MOD13A1"
start_date = "2022-08-12"
end_date = "2022-08-29"
bounding_box = [114.5, 34.5, 122.5, 38.5]  # 山东省

# 输出目录
out_dir = r'D:\Rsdata\MODIS\2022-08'
os.makedirs(out_dir, exist_ok=True)

# 创建下载器
modis_downloader = MODISDataDownloader(
    username=username,
    password=password,
    download_path=out_dir,
    enable_logging=True,
    max_workers=4
)

# 搜索并下载
result = modis_downloader.search_and_download(
    short_name=short_name,
    start_date=start_date,
    end_date=end_date,
    bounding_box=bounding_box,
    use_earthaccess=True,
    threads=4,
    decompress=False
)

if result:
    print(f"下载完成！文件保存在: {out_dir}")
else:
    print("下载失败或未找到数据")
```

### 示例2: 批量下载多个数据集

```python
datasets = [
    {"name": "MOD13A1", "desc": "植被指数"},
    {"name": "MOD11A1", "desc": "地表温度"},
    {"name": "MOD15A2H", "desc": "叶面积指数"}
]

for dataset in datasets:
    print(f"下载 {dataset['desc']} ({dataset['name']})...")
    
    result = modis_downloader.search_and_download(
        short_name=dataset['name'],
        start_date="2022-08-01",
        end_date="2022-08-31",
        bounding_box=[114.5, 34.5, 122.5, 38.5],
        destination=f"./modis_data/{dataset['name']}",
        use_earthaccess=True,
        threads=2
    )
    
    if result:
        print(f"✓ {dataset['desc']} 下载完成")
    else:
        print(f"✗ {dataset['desc']} 下载失败")
```

## 🧪 测试

运行测试脚本验证功能：

```bash
python test_modis_downloader.py
```

测试脚本提供两种模式：
1. **完整测试**: 需要NASA Earthdata账号
2. **Earth Access测试**: 仅测试搜索功能

## ⚠️ 注意事项

1. **账号注册**: 需要注册 [NASA Earthdata](https://urs.earthdata.nasa.gov/) 账号
2. **网络环境**: 建议使用稳定的网络连接
3. **存储空间**: MODIS数据文件较大，确保有足够的存储空间
4. **代理配置**: 如果网络受限，请配置代理
5. **数据格式**: 下载的数据通常为HDF格式，需要专门的工具处理

## 🔗 相关链接

- [NASA Earthdata](https://urs.earthdata.nasa.gov/)
- [Earth Access 文档](https://nsidc.github.io/earthaccess/)
- [MODIS 产品说明](https://modis.gsfc.nasa.gov/data/dataprod/)

## 📞 技术支持

如果遇到问题，请检查：
1. 网络连接是否正常
2. 账号密码是否正确
3. 代理配置是否正确
4. 依赖库是否安装完整 