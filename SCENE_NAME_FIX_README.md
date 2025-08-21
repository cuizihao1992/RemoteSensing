# 场景名称提取问题修复说明

## 问题描述

在之前的实现中，`extract_scene_name_from_url` 方法从下载URL中提取产品ID（UUID），而不是实际的产品名称。这导致场景存在检查失败，因为：

- **提取的名称**: `156c0ed7-3be6-5db0-a8cc-bea24a6745d5` (UUID)
- **实际文件名**: `S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410.zip`

另外，从 `download_scene_info` 获取的产品名称包含 `.SAFE` 后缀，但实际下载的文件是 `.zip` 格式，需要去掉 `.SAFE` 后缀才能正确匹配。

## 解决方案

### 1. 修改主下载循环 (`if __name__ == "__main__":` 部分)

**修改前**:
```python
# 检查是否已经存在该景影像
scene_name = sentinel_downloader.extract_scene_name_from_url(url)
print(f'DEBUG: Extracted scene name = {scene_name}')
```

**修改后**:
```python
# 从download_scene_info中获取产品名称，而不是从URL中提取
scene_name = None
if idx < len(sentinel_downloader.download_scene_info):
    scene_info = sentinel_downloader.download_scene_info[idx]
    if len(scene_info) >= 2:
        scene_name = scene_info[1]  # 产品名称在第二个位置
        # 如果产品名称以.SAFE结尾，去掉这个后缀
        if scene_name.endswith('.SAFE'):
            scene_name = scene_name[:-5]  # 去掉.SAFE后缀
        print(f'DEBUG: Product ID = {scene_info[0]}')
        print(f'DEBUG: Product Name (original) = {scene_info[1]}')
        print(f'DEBUG: Product Name (cleaned) = {scene_name}')
```

### 2. 移除 `download_data_stream` 方法中的重复检查

**修改前**:
```python
def download_data_stream(self, url, destination, filename=None, bar_position=0, decompress=True, max_retries=5):
    try:
        if destination is None:
            self.handle_error(f"TypeError: destination is None.")
            return None, None
        
        # 检查是否已经存在该景影像
        scene_name = self.extract_scene_name_from_url(url)
        if scene_name and self.check_scene_exists_in_directory(scene_name, destination):
            self.log_progress(f'Scene {scene_name} already exists in {destination}, skipping download.')
            return destination, scene_name
```

**修改后**:
```python
def download_data_stream(self, url, destination, filename=None, bar_position=0, decompress=True, max_retries=5):
    try:
        if destination is None:
            self.handle_error(f"TypeError: destination is None.")
            return None, None
```

## 数据源说明

### `download_scene_info` 结构

根据 `send_request` 方法的实现，`download_scene_info` 的数据结构为：

```python
result_list = [[item['Id'], item['Name']] for item in response_json.get('value', [])]
```

每个元素包含：
- `[0]`: 产品ID (UUID)
- `[1]`: 产品名称 (如 `S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410`)

### URL结构

下载URL的格式为：
```
https://zipper.dataspace.copernicus.eu/odata/v1/Products(156c0ed7-3be6-5db0-a8cc-bea24a6745d5)/$value
```

其中括号内的是产品ID（UUID），不是产品名称。

## 测试验证

### 测试1: 基本逻辑测试 (`test_scene_name_fix.py`)

验证从 `download_scene_info` 中正确提取产品名称的逻辑。

**输出示例**:
```
Product ID = 156c0ed7-3be6-5db0-a8cc-bea24a6745d5
Product Name = S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410
Scene name from scene_info = S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410
```

### 测试2: 文件存在检查测试 (`test_with_existing_file.py`)

验证当文件确实存在时，能够正确跳过下载。

**输出示例**:
```
Scene exists check = True
Scene S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410 already exists in test_download_dir, would skip download.
```

## 预期效果

修改后，当运行下载脚本时：

1. **正确的产品名称**: 从 `download_scene_info` 中获取实际的产品名称
2. **准确的存在检查**: 使用正确的产品名称检查文件是否存在
3. **有效的跳过逻辑**: 如果文件已存在，会正确跳过下载并显示相应信息

**调试输出示例**:
```
DEBUG: Product ID = 156c0ed7-3be6-5db0-a8cc-bea24a6745d5
DEBUG: Product Name (original) = S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410.SAFE
DEBUG: Product Name (cleaned) = S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410
DEBUG: URL = https://zipper.dataspace.copernicus.eu/odata/v1/Products(156c0ed7-3be6-5db0-a8cc-bea24a6745d5)/$value
DEBUG: Scene name from scene_info = S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410
DEBUG: Scene exists check = True
Scene S2A_MSIL2A_20220910T023541_N0400_R089_T51SVA_20220910T072410 already exists in G:\Rsdata\Sentinel-2\L2A\2022-09-, skipping download.
```

## 文件修改清单

1. `SatelliteDataUtils/Downloader/SentinelDataDownloader.py` - 主修改文件
2. `test_scene_name_fix.py` - 测试脚本1
3. `test_with_existing_file.py` - 测试脚本2
4. `SCENE_NAME_FIX_README.md` - 本文档

## 注意事项

- 确保 `download_scene_info` 在调用下载循环之前已经正确填充
- 索引 `idx` 必须与 `download_scene_info` 和 `urls` 列表的索引对应
- 如果 `download_scene_info` 为空或索引超出范围，会回退到下载所有文件 