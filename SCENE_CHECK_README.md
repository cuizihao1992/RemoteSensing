# Sentinel数据下载器 - 场景检查功能

## 功能概述

在SentinelDataDownloader.py中新增了场景检查功能，可以避免重复下载已经存在的景影像数据。

## 新增方法

### 1. `check_scene_exists_in_directory(scene_name, directory)`

检查指定目录中是否已经存在该景影像。

**参数：**
- `scene_name`: 景影像名称
- `directory`: 检查目录

**返回值：**
- `True`: 景影像已存在
- `False`: 景影像不存在

**检查逻辑：**
1. 检查 `.SAFE` 目录是否存在
2. 检查 `.zip` 文件是否存在
3. 检查目录中是否有以该景名开头的文件或目录

### 2. `extract_scene_name_from_url(url)`

从下载URL中提取景影像名称。

**参数：**
- `url`: 下载URL

**返回值：**
- 景影像名称（字符串）
- `None`: 如果无法提取

## 使用示例

### 在主程序中自动检查

```python
for idx, url in enumerate(urls):
    print(f'{idx+1} / {nImages}, {start_date} to {end_date}')
    
    # 检查是否已经存在该景影像
    scene_name = sentinel_downloader.extract_scene_name_from_url(url)
    if scene_name and sentinel_downloader.check_scene_exists_in_directory(scene_name, out_dir):
        print(f'Scene {scene_name} already exists in {out_dir}, skipping download.')
        continue
    
    # 如果不存在，则下载
    sentinel_downloader.download_data_stream(url, out_dir, decompress=False)
```

### 手动检查

```python
# 创建下载器实例
downloader = SentinelDataDownloader(username="your_username", password="your_password")

# 检查特定场景是否存在
scene_name = "S2A_MSIL2A_20220901T000000_N0400_R000_T00XXX_20220901T000000"
directory = r"G:\Rsdata\Sentinel-2\L2A\2022-09-"

if downloader.check_scene_exists_in_directory(scene_name, directory):
    print(f"Scene {scene_name} already exists")
else:
    print(f"Scene {scene_name} does not exist")
```

## 支持的格式

该功能支持以下格式的景影像：

1. **`.SAFE` 目录**: Sentinel-2的标准目录格式
2. **`.zip` 文件**: 压缩格式的景影像
3. **其他格式**: 以景名开头的任何文件或目录

## 注意事项

1. 检查是基于景影像名称进行的，确保URL格式正确
2. 如果目录不存在，函数会返回 `False`
3. 检查是大小写敏感的
4. 建议在下载前进行检查，可以节省时间和带宽

## 测试

运行测试脚本验证功能：

```bash
python test_scene_check.py
```

这将创建一个测试环境并验证场景检查功能是否正常工作。 