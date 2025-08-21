# Remote Sensing Data Pipeline Project

一个综合的遥感数据处理管道项目，支持多种卫星数据源的下载、处理和转换。

## 🚀 项目特性

- **多卫星支持**: Landsat, Sentinel, MODIS, 高分系列等
- **自动化下载**: 支持批量下载和断点续传
- **数据处理**: 格式转换、质量检查、元数据管理
- **Web服务**: 提供RESTful API接口
- **模块化设计**: 易于扩展和维护

## 📁 项目结构

```
RemoteSensing/
├── SatelliteDataUtils/          # 核心工具包
│   ├── Downloader/             # 数据下载器
│   ├── Converter/              # 格式转换器
│   ├── MetadataImporter/       # 元数据导入器
│   ├── RasterDataImporter/     # 栅格数据导入器
│   ├── FileHandler/            # 文件处理器
│   ├── Logger/                 # 日志系统
│   └── service/                # Web服务
├── .venv/                      # Python虚拟环境
├── requirements.txt            # 项目依赖
└── README.md                   # 项目说明
```

## 🛠️ 安装和配置

### 1. 克隆项目
```bash
git clone <repository-url>
cd RemoteSensing
```

### 2. 激活虚拟环境
```bash
# Windows
.venv\Scripts\Activate.ps1

# Linux/Mac
source .venv/bin/activate
```

### 3. 安装依赖
```bash
pip install -r SatelliteDataUtils/requirements.txt
```

### 4. 配置环境
项目包含敏感信息清理后的配置文件模板。请根据您的实际环境修改配置：

```bash
# 复制配置文件模板
cp SatelliteDataUtils/config_template.yaml config.yaml

# 编辑配置文件，填入您的实际配置
# 包括数据库连接信息、API密钥等
```

**重要**: 请确保不要将包含真实凭据的配置文件提交到版本控制系统。

## 📖 使用方法

### 基本使用

```python
from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader

# 创建下载器实例
downloader = SentinelDataDownloader(
    username="your_username",
    password="your_password",
    download_path="./data"
)

# 搜索和下载数据
downloader.search_scene(
    start_date="2023-01-01",
    end_date="2023-01-31",
    collection="SENTINEL-2",
    query_name="L2A"
)
```

### Web服务

```bash
# 启动Web服务
cd SatelliteDataUtils/service
python run_server.py
```

服务将在 `http://localhost:8000` 启动，提供RESTful API接口。

## 🔧 开发工具

### 项目初始化脚本
```bash
# 快速初始化新项目
python quick_init.py

# 完整项目初始化
python setup_project.py
```

### 代码质量
```bash
# 格式化代码
black .

# 代码检查
flake8 .

# 运行测试
pytest
```

## 📊 支持的卫星数据

| 卫星 | 数据类型 | 支持功能 |
|------|----------|----------|
| Sentinel-1 | SAR | 下载、转换、处理 |
| Sentinel-2 | 光学 | 下载、转换、处理 |
| Sentinel-3 | 海洋 | 下载、转换、处理 |
| Landsat 8/9 | 光学 | 下载、转换、处理 |
| MODIS | 多光谱 | 下载、转换、处理 |
| 高分系列 | 光学 | 下载、转换、处理 |

## 🔐 认证配置

### Sentinel数据访问
1. 注册账号: https://dataspace.copernicus.eu/
2. 获取用户名和密码
3. 在代码中配置认证信息

### Landsat数据访问
1. 注册USGS账号: https://ers.cr.usgs.gov/
2. 获取API密钥
3. 配置认证信息

## 📝 日志和监控

项目包含完整的日志系统：
- 下载进度跟踪
- 错误处理和重试
- 性能监控
- 数据质量检查

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📞 联系方式

- 项目维护者: [Your Name]
- 邮箱: [your.email@example.com]
- 项目链接: [https://github.com/username/RemoteSensing]

## 🙏 致谢

感谢以下开源项目的支持：
- [GDAL](https://gdal.org/) - 地理空间数据处理
- [Rasterio](https://rasterio.readthedocs.io/) - 栅格数据处理
- [GeoPandas](https://geopandas.org/) - 地理数据处理
- [FastAPI](https://fastapi.tiangolo.com/) - Web框架

---

**注意**: 使用前请确保遵守相关数据源的使用条款和许可证。 