# RemoteSensing 项目说明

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

## 📖 使用方法

### 基本使用
```python
from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader
downloader = SentinelDataDownloader(
    username="your_username",
    password="your_password",
    download_path="./data"
)
downloader.search_scene(
    start_date="2023-01-01",
    end_date="2023-01-31",
    collection="SENTINEL-2",
    query_name="L2A"
)
```

### Web服务
```bash
cd SatelliteDataUtils/service
python run_server.py
```

## 📂 目录结构
├── requirements.txt            # 项目依赖
└── README.md                   # 项目说明