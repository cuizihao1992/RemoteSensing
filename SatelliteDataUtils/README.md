# SatelliteDataUtils

## 版本号：v0.1.0

---

## 简介

### oge的自动化导入工具

- 设置需要导入的景，运行DataPipeline即可自动完成:
  - 数据下载
  - Cloud Optimized Geotiff切片
  - 元数据导入到PostgreSQL数据库
  - 切片数据上传对象服务器。
- 也可以单独使用上述的一部分功能。
- 支持Landsat和Sentinel数据。
- 支持PostgreSQL元数据数据库。
- 支持对象存储服务器: BOS和Minio。

---

## 安装指南

### 安装步骤

下载源代码 (武大内网/VPN):
```bash
git clone ssh://git@125.220.153.26:10023/zhuangyonglei/SatelliteDataUtils.git
```
执行以下命令安装依赖库:
```bash
cd SatelliteDataUtils
pip install -r requirements.txt
```

---

## 快速入门
### 使用所有模块的导入流程:
**使用Landsat的自动化导入流程:**
- 使用命令行直接进行配置:
  - 终端运行程序：
    - 查看帮助信息：
      - `python -m SatelliteDataUtils.LandsatDataPipeline -h`
- 使用yaml的方式进行参数配置:
  - 修改 landsat_cfg.yaml 中的配置文件：
    - 包括：下载配置、转换路径、数据库信息和对象存储服务器的信息
    - 终端运行程序：
      - `python -m SatelliteDataUtils.LandsatDataPipeline --yaml-config SatelliteDataUtils/landsat_cfg.yaml`
<details>
<summary>Landsat--YAML配置</summary>

```yaml
log:
  # 日志文件名
  log_filename: "landsat8.log"
  # 是否启用日志记录
  enable_logging: true
  # 日志级别
  log_level: "info"

  # Register from https://ers.cr.usgs.gov/register/
  # 完成注册后，你必须申请M2M API权限 https://m2m.cr.usgs.gov/api/docs/json/
download_module:
  # 用户名
  username: "MrYesterday"
  # 密码
  password: "NotARealPassword"
  # 下载路径
  download_path: "./landsat8"
  # 下载最大工作线程数
  download_max_worker: 1
  # 代理配置
  proxies: null
  # e.g.
  #  proxies:
  #    http: 'https://localhost:7897'
  #    https: 'https://localhost:7897'
  # 是否跳过已经导入的景
  check_filename: true

convert_module:
  # 切片输入数据路径, 同一数据流下设置与下载路径相同
  convert_input_data: "./landsat8"
  # 切片输出数据路径
  convert_output_data: "./landsat8_cog"
  # 切片采样步长
  tile_size: 256
  # 基于下载解压场景文件为单位的处理
  scene_based: true
  # 最大切片工作进程数
  convert_max_worker: 16

postgresql:
  # 数据库主机
  db_host: "120.48.44.57"
  # 数据库端口
  db_port: 3306
  # 数据库用户名
  db_user: "oge"
  # 数据库密码
  db_password: "ypfamily608"
  # 数据库名
  db_name: "oge"

metadata_module:
  # 元数据输入, 使用整个数据流的下载会自动生成不必设置
  metadata_input: ''

upload_module:
  # 对象服务器类型
  server_type: "bos"
  # 对象服务器 主机域名
  server_host: "bj.bcebos.com"
  # BOS访问密钥ID
  access_key_id: "YOUR_ACCESS_KEY_ID"
  # BOS访问密钥
  secret_access_key: "YOUR_SECRET_ACCESS_KEY"
  # 上传最大工作线程数
  upload_max_worker: 16

utils:
  # 景名正则过滤
  filename_filter: 'LC08|LT08'
  # 清除下载临时文件
  clear_origin_temp_files: false
  # 清除切片临时文件
  clear_cog_temp_files: false

search_dataset:
  # 目录,用于识别与给定应用程序关联的数据集
  catalog: null
  # 分类 ID
  category_id: null
  # 数据集名称
  dataset_name: 'landsat_ot_c2_l1'
  # 临时过滤开始日期，支持格式：YYYY-MM-DD
  start_date:  '2020-01-01'
  # 临时过滤结束日期，支持格式：YYYY-MM-DD
  end_date: '2020-05-30'
  # 空间过滤类型,输入mbr/geojson
  spatial_filter_type: 'mbr'
  # type为mbr有效,空间过滤边界框, 输入python列表串, 分别表示西南 东北角点 纬度经度
  bbox:
    - 0.5581 # 左下纬度
    - 0.9969 # 左下经度
    - 30.1719 # 右上纬度
    - 106.5972 # 右上经度
  # 数据集排序字段
  sort_field: null
  # 数据集排序方向
  sort_direction: 'asc'

search_scene:
  # 景开始日期，支持格式：YYYY-MM-DD
  start_date:  '2020-01-01'
  # 景结束日期，支持格式：YYYY-MM-DD
  end_date: '2020-05-30'
  # 空间过滤类型,输入mbr/geojson
  spatial_filter_type: 'mbr'
  # type为mbr有效,空间过滤边界框, 输入python列表串, 分别表示西南 东北角点 纬度经度
  bbox:
    - 0.5581 # 左下纬度
    - 0.9969 # 左下经度
    - 30.1719 # 右上纬度
    - 106.5972 # 右上经度
  # 景云量最小值
  cloud_min: 0
  # 景云量最大值
  cloud_max: 100
  # 包含未知云量
  unknown_cloud: true
  # 景排序字段
  sort_field: null
  # 景排序方向
  sort_direction: 'asc'
  # 起始序号
  starting_number: 2
  # 最大结果数
  max_results: 1

```

</details>

**使用Sentinel的自动化导入流程:**  
- 使用命令行直接进行配置:
  - 终端运行程序：
    - 查看帮助信息：
      - `python -m SatelliteDataUtils.SentinelDataPipeline -h`
- 使用yaml的方式进行参数配置:
  - 修改 sentinel_cfg.yaml 中的配置文件：
    - 包括：下载配置、转换路径、数据库信息和对象存储服务器的信息
    - 终端运行程序：
      - `python -m SatelliteDataUtils.SentinelDataPipeline --yaml-config SatelliteDataUtils/sentinel_cfg.yaml`
<details>
<summary>Sentinel--YAML配置</summary>

```yaml
log:
  # 日志文件名
  log_filename: "sentinel2.log"
  # 是否启用日志记录
  enable_logging: true
  # 日志级别
  log_level: "info"

  # Register from https://dataspace.copernicus.eu/
download_module:
  # 用户名
  username: "gloryFading@protonmail.com"
  # 密码
  password: "7OnlyDayDream."
  # 下载路径
  download_path: "./sentinel2"
  # 下载最大工作线程数
  download_max_worker: 1
  # 代理配置
  proxies: null
  # e.g.
  #  proxies:
  #    http: 'https://localhost:7897'
  #    https: 'https://localhost:7897'
  # 是否跳过已经导入的景
  check_filename: true

convert_module:
  # 切片输入数据路径, 同一数据流下设置与下载路径相同
  convert_input_data: "./sentinel2"
  # 切片输出数据路径
  convert_output_data: "./sentinel2_cog"
  # 切片采样步长
  tile_size: 256
  # 基于下载解压场景文件为单位的处理，单独使用时为false
  scene_based: true
  # 最大切片工作进程数
  convert_max_worker: 16

postgresql:
  # 数据库主机
  db_host: "120.48.44.57"
  # 数据库端口
  db_port: 3306
  # 数据库用户名
  db_user: "oge"
  # 数据库密码
  db_password: "ypfamily608"
  # 数据库名
  db_name: "oge"

metadata_module:
  # 元数据输入, 使用整个数据流的下载会自动生成不必设置
  metadata_input: ''

upload_module:
  # 对象服务器类型
  server_type: "bos"
  # 对象服务器 主机域名
  server_host: "bj.bcebos.com"
  # BOS访问密钥ID
  access_key_id: "YOUR_ACCESS_KEY_ID"
  # BOS访问密钥
  secret_access_key: "YOUR_SECRET_ACCESS_KEY"
  # 上传最大工作线程数
  upload_max_worker: 16

utils:
  # 清除下载临时文件
  clear_origin_temp_files: false
  # 清除切片临时文件
  clear_cog_temp_files: false

search_scene:
  # 景名搜索关键字
  query_name: 'L1C'
  # 数据集名称
  collection: 'SENTINEL-2'
  # 景开始日期，支持格式：YYYY-MM-DD | YYYY-MM-DD HH:MM:SS
  start_date:  '2024-01-01'
  # 景结束日期，支持格式：YYYY-MM-DD | YYYY-MM-DD HH:MM:SS
  end_date: '2024-01-02'
  # 景地理空间过滤类型,输入point/polygon
  area_type: 'polygon'
  # type为point时输入一个经纬度元组，如(100,30); type为polygon时输入一个元组的经纬度元组坐标列表，如[(180,0),(0,90),(-180,0),(0,-90)]
  coordinates: null
# e.g.
#  area_type: 'point'
#  coordinates: [100,30]
# e.g.
#  area_type: 'polygon'
#  coordinates:
#    - [180, 0]
#    - [0, 90]
#    - [-180, 0]
#    - [0, -90]
  # 景云量最小值
  cloud_min: 0
  # 景云量最大值
  cloud_max: 100
  # 景排序字段
  orderby_option: "ContentDate/Start"
  # 景排序方向
  orderby_direction: 'asc'
  # 起始序号
  starting_number: 80
  # 最大结果数
  max_results: 1
  # 是否返回结果数量,启用会延缓查询速度
  count: false
  # 展开查询结果,可选值Attributes/Assets/none, expand选项使用户能够查看每个返回结果的完整元数据
  expand: null
```

</details>

---

## 详细功能说明(单独使用各个模块)

### 功能一：Downloader 数据下载

- **用途1**：开源数据的下载
  - **特别注意**：需要注册账号，Landsat数据集还需要申请M2M权限 https://m2m.cr.usgs.gov/api/docs/json/
  - **支持数据**：
    - Landsat
    - Sentinel
  - **参数含义与上述的YAML配置是一致的**
  - **操作方法**：
    - Landsat-8:
    - 添加如下代码:
    ```python
    import logging
    from SatelliteDataUtils.Downloader.LandsatDataDownloader import LandsatDataDownloader
    downloader = LandsatDataDownloader("username", "password", download_path="./", enable_processbar=True,
                                         enable_logging=True, log_level=logging.INFO, max_workers=5)
    # 数据集搜索
    downloader.search_dataset(dataset_name="landsat_ot_c2_l1", start_date='2020-01-01', end_date='2020-05-30',
                                spatial_filter_type='mbr', bbox=[0, 0, 30, 100], sort_field=None, sort_direction='asc')
    # 场景搜索
    downloader.search_scene(start_date="2020-01-01", end_date="2020-12-31", spatial_filter_type='mbr',
                              bbox=[30, 120, 40, 130], cloud_min=0, cloud_max=100, unknown_cloud=True,
                              sort_direction='asc',
                              starting_number=0, max_results=1)
    # 下载数据
    downloader.download_data_multi_thread()
      ```
    - Sentinel-2:
    - 添加如下代码: 
    ```python
    import logging
    from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader
    downloader = SentinelDataDownloader("username", "password", download_path="./", enable_processbar=True,
                                            enable_logging=True, log_level=logging.INFO, max_workers=5)
    # 场景搜索
    downloader.search_scene(query_name="L1C", collection="SENTINEL-2", start_date="2024-01-01", end_date="2024-01-02",
                                area_type="polygon", coordinates=[(73, 3), (73, 53), (135, 53), (135, 3), (73, 3)], cloud_min=0,
                                cloud_max=100, orderby_option="ContentDate/Start", orderby_direction="asc",
                                starting_number=0, max_results=1, count=False, expand=None)
    # 下载数据
    downloader.download_data_multi_thread()
    ```

- **用途2**：缩略图下载
  - **支持数据**：
    - Sentinel
  - **特别注意**
    - 需要在Downloader的search_scene中设置quick_look=True。
    - 初始化是设置最大下载线程池可以设置大一些，提高下载速度。
  - **操作方法**：
  - Sentinel
  - 添加如下代码:
  ```python
  import logging
  from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader
  downloader = SentinelDataDownloader("username", "password", download_path="./", enable_processbar=True,
                                        enable_logging=True, log_level=logging.INFO, max_workers=5)
  # 场景搜索
  downloader.search_scene(query_name='L1C', start_date='2023-05-01', end_date='2023-06-01',
                                                 collection='SENTINEL-2', area_type='polygon',
                                                 coordinates=[(73, 3), (73, 53), (135, 53), (135, 3), (73, 3)],
                                                 cloud_min=0, cloud_max=100, orderby_option='ContentDate/Start',
                                                 orderby_direction='asc',
                                                 starting_number=0, max_results=500, validate_url=False,
                                                 count=False, quick_look=True)
  # 下载数据
  downloader.download_data_multi_thread()
  ```

### 功能二：Converter 数据切片

- **用途**：对下载的数据切片成Cloud Optimized Geotiff格式
  - **支持数据**：
    - Landsat
    - Sentinel
  - **参数含义与上述的YAML配置是一致的**
  - **操作方法**：
    - Landsat-8:
    - 添加如下代码:
    ```python
    import logging
    from SatelliteDataUtils.Converter.LandsatConverter import LandsatConverter
    converter = LandsatConverter(input_data="./landsat8", output_data="./landsat8_cog",
                                  tile_size=256, scene_based=False, max_workers=16, enable_logging=True,
                                  log_level=logging.INFO)
    # 切片数据
    converter.run_conversion()
    ```
    - 特别注意: 
      - 切片转换只保留以B数字开头的波段数据，如B1、B2、B3、B4、B5、B6、B7、B8、B9、B10、B11。
      - **scene_based=True** 表示基于下载解压场景文件为单位的处理。
        - 意味着会检索输入路径input_data下所有子目录作为景名的文件夹，按照文件夹为单位进行切片转换。
        - 切片的输出结果也会创建景的文件夹。
      - **scene_based=False** 表示单个文件为单位的处理。
        - 意味着会递归检索输入路径input_data下的所有.TIF文件(包含所有子目录)。
        - 生成的所有切片数据都会放在output_data目录下，不会创建景的文件夹。
    - Sentinel-2:
    - 添加如下代码:
    ```python
    import logging
    from SatelliteDataUtils.Converter.SentinelConverter import SentinelConverter
    converter = SentinelConverter(convert_input="./sentinel2", convert_output="./sentinel2_cog",
                                    tile_size=256, process_dir_based=False, max_workers=16, enable_logging=True,
                                    log_level=logging.INFO)
    # 切片数据
    converter.run_conversion()
    ```
    - 特别注意: 
      - 切片转换只保留以B数字开头的波段数据，如B01、B02、B03、B04、B05、B06、B07、B08、B8A、B09、B10、B11、B12。
      - **process_dir_based=True** 表示基于下载解压场景文件为单位的处理。
        - 意味着会检索输入路径convert_input下所有子目录作为景名的文件夹，按照文件夹为单位进行切片转换。
        - 切片的输出结果也会创建景的文件夹。
      - **process_dir_based=False** 表示单个文件为单位的处理。
        - 意味着会递归检索输入路径convert_input下的所有.TIF文件(包含所有子目录)。
        - 生成的所有切片数据都会放在convert_output目录下，不会创建景的文件夹。

---

### 功能三：RasterDataImporter 栅格数据导入
- **用途**：将切片数据导入到对象服务器中
- **支持数据**：
  - Landsat
  - Sentinel
  - **参数含义与上述的YAML配置是一致的**
  - **操作方法**：
    - Landsat-8:
    - 添加如下代码:
    ```python
    import logging
    from SatelliteDataUtils.RasterDataImporter.LandsatRasterDataImporter import LandsatRasterDataImporter
    raster_importer = LandsatRasterDataImporter(server_type="bos", server_host="bj.bcebos.com",
                                                access_key_id="YOUR_ACCESS_KEY_ID",
                                                secret_access_key="YOUR_SECRET_ACCESS_KEY",
                                                max_workers=16, enable_logging=True, log_level=logging.INFO)
    # 导入数据
    raster_importer.upload_landsat_object_multi(local_scene=r'landsat8_cog')
    ```
    - **特别注意**:
      - **local_scene**参数为切片数据的本地路径，
        - 必须是以景为单位组织的目录字符串，e.g. './landsat8_cog'
        - 或者景文件夹列表，e.g. ['./landsat8_cog/scene1', './landsat8_cog/scene2']
        - 递归扫描每一景所有命名包含B的波段切片数据。
      - **server_type**参数为对象服务器类型，支持bos和minio。
    - Sentinel-2:
    - 添加如下代码:
    ```python
    import logging
    from SatelliteDataUtils.RasterDataImporter.SentinelRasterDataImporter import SentinelRasterDataImporter
    raster_importer = SentinelRasterDataImporter(server_type="bos", server_host="bj.bcebos.com",
                                                  access_key_id="YOUR_ACCESS_KEY_ID",
                                                  secret_access_key="YOUR_SECRET_ACCESS_KEY",
                                                  max_workers=16, enable_logging=True, log_level=logging.INFO)
    # 导入数据
    raster_importer.upload_sentinel_object_multi(local_scene=r'sentinel2_cog')
    ```
    - **特别注意**:
      - **local_scene**参数为切片数据的本地路径，
        - 必须是以景为单位组织的目录字符串，e.g. './sentinel2_cog'
        - 或者景文件夹列表，e.g. ['./sentinel2_cog/scene1', './sentinel2_cog/scene2']
        - 递归扫描每一景所有命名包含B的波段切片数据。
      - **server_type**参数为对象服务器类型，支持bos和minio。

---
## SatelliteDataUtils 目录结构说明
- `BaseDataPipeline.py`: 定义了基础数据处理管道的类，为其他数据处理管道提供了基础功能。
- `LandsatDataPipeline.py`: 实现了针对Landsat数据的处理管道，包括数据下载、转换、导入等功能。
- `SentinelDataPipeline.py`: 实现了针对Sentinel数据的处理管道，包括数据下载、转换、导入等功能。
- `Downloader/`: 数据下载模块目录。
  - `BaseDataDownloader.py`: 定义了基础数据下载功能的类，为其他数据下载模块提供了基础功能。
  - `LandsatDataDownloader.py`: 实现了针对Landsat数据的下载功能。
  - `SentinelDataDownloader.py`: 实现了针对Sentinel数据的下载功能。
- `Converter/`: 数据转换模块目录。
  - `BaseConverter.py`: 定义了基础数据转换功能的类，为其他数据转换模块提供了基础功能。
  - `LandsatConverter.py`: 实现了针对Landsat数据的转换功能。
  - `SentinelConverter.py`: 实现了针对Sentinel数据的转换功能。
- `MetadataImporter/`: 元数据导入模块目录。
  - `SQLConnector/`: SQL连接器模块目录。
    - `BaseSQLConnector.py`: 定义了基础PostgreSQL连接器功能的类，提供基础的连接数据库接口。
  - `BaseMetadataImporter.py`: 定义了基础元数据导入功能的类，为其他元数据导入模块提供了基础功能。
  - `LandsatMetadataImporter.py`: 实现了针对Landsat数据的元数据导入功能。
  - `SentinelMetadataImporter.py`: 实现了针对Sentinel数据的元数据导入功能。
- `RasterDataImporter/`: 栅格数据导入模块目录。
  - `BaseRasterDataImporter.py`: 定义了基础栅格数据导入功能的类，为其他栅格数据导入模块提供了基础功能。
  - `LandsatRasterDataImporter.py`: 实现了针对Landsat数据的栅格数据导入功能。
  - `SentinelRasterDataImporter.py`: 实现了针对Sentinel数据的栅格数据导入功能。
- `Logger/`: 日志模块目录，包含了日志模块的基类。
  - `BaseLogger.py`: 定义了日志模块的基类，在各个模块中使用该类实现日志记录功能。
- `FileHandler/`: 文件处理模块目录。
  - `BaseFileHandler.py`: 定义了基础文件处理功能的类，各个模块的一些通用操作功能函数。
<details>
<summary>项目结构</summary>

SatelliteDataUtils/  
├── __init__.py  
├── BaseDataPipeline.py  
├── LandsatDataPipeline.py  
├── SentinelDataPipeline.py  
├── Logger/  
│   ├── __init__.py  
│   └── BaseLogger.py  
├── FileHandler/  
│   ├── __init__.py  
│   └── BaseFileHandler.py  
├── Downloader/  
│   ├── __init__.py  
│   ├── BaseDataDownloader.py  
│   ├── LandsatDataDownloader.py  
│   └── SentinelDataDownloader.py  
├── Converter/  
│   ├── __init__.py   
│   ├── BaseConverter.py    
│   ├── LandsatConverter.py  
│   └── SentinelConverter.py  
├── MetadataImporter/  
│   ├── SQLConnector/  
│   │   ├── __init__.py  
│   │   └── BaseSQLConnector.py  
│   ├── __init__.py  
│   ├── BaseMetadataImporter.py  
│   ├── LandsatMetadataImporter.py  
│   └── SentinelMetadataImporter.py  
└── RasterDataImporter/  
    ├── __init__.py  
    ├── BaseRasterDataImporter.py  
    ├── LandsatRasterDataImporter.py  
    └── SentinelRasterDataImporter.py  

</details>

---

## TIPS

如有任何问题或者建议，请联系我：

- Email: **2282431011@qq.com**
- 备用Email: **yonglei_zhuang@outlook.com**

