import logging
import shutil
from datetime import datetime
import os
import re
import xml.etree.ElementTree as ElementTree

import psycopg

from SatelliteDataUtils.MetadataImporter.BaseMetadataImporter import BaseMetadataImporter
from osgeo import gdal
import platform
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir


class LandsatMetadataImporter(BaseMetadataImporter):
    def __init__(self, metadata_input, db_host=None, db_port=None, db_user=None, db_password=None, db_name=None,
                 log_filename='Meta_debug.log', enable_logging=True, log_level=logging.INFO,
                 clean_scene_file=False):
        super(LandsatMetadataImporter, self).__init__(metadata_input, log_filename, enable_logging, log_level,
                                                      db_host, db_port, db_user, db_password, db_name)
        self.clean_scene_file = clean_scene_file
        self.clean_ignore_scene = False  # 是否开启 删除投影方法不为UTM的源文件
        self.current_scene_dir = None

    def search_nested_dict(self, origin_dict, key):
        """
        在嵌套字典中搜索指定的键，并返回其值。
        如果找到多个匹配的键，只返回第一个找到的值。
        如果没有找到匹配的键，返回None。
        """
        if key in origin_dict:
            return origin_dict[key]
        for value in origin_dict.values():
            if isinstance(value, dict):
                result = self.search_nested_dict(value, key)
                if result is not None:
                    return result
        return None

    def search_dict(self, origin_dict, key, default_group=None):
        if isinstance(origin_dict, dict):
            if isinstance(default_group, str) and isinstance(origin_dict[default_group], dict):
                if key in origin_dict[default_group]:
                    return origin_dict[default_group][key]
            return self.search_nested_dict(origin_dict, key)
        return None

    def parse_MTL_txt(self, file_path):
        """
        解析给定的LANDSAT元数据txt文本文件，并返回一个嵌套的字典。
        """
        with open(file_path, 'r', encoding='UTF-8') as file:
            lines = file.readlines()
            # 用于存储解析后的数据的栈
        stack = []
        # 用于存储原始数据的字典
        origin_dict = {}
        # 遍历文件的每一行
        for line in lines:
            line = line.strip()
            # 跳过空行
            if not line:
                continue
                # 检查是否是一个组的开始
            if line.startswith('GROUP') or line.startswith('END_GROUP'):
                # 提取组名
                group_name = line.split(' = ')[1].strip() if line.startswith('GROUP') else line.split(' = ')[0].strip(
                    'END_')
                # 如果是组的开始，创建一个新的字典并将其推入栈中
                if line.startswith('GROUP'):
                    new_dict = {}
                    stack.append((group_name, new_dict))
                    # 如果是组的结束，从栈中弹出字典，并将其添加到上一级字典中（如果有的话）
                else:
                    group_name, group_dict = stack.pop()
                    if stack:
                        parent_group_name, parent_dict = stack[-1]
                        parent_dict[group_name] = group_dict
                    else:
                        origin_dict[group_name] = group_dict
                        # 如果不是组的开始或结束，解析键值对
            elif line.startswith('END'):
                pass
            else:
                key, value = line.split(' = ')
                # 去除前后的空白字符，并移除双引号
                key = key.strip()
                value = value.strip().replace("\"", "")
                # 获取当前组字典
                current_dict = stack[-1][1] if stack else origin_dict
                # 将键值对添加到当前组字典中
                current_dict[key.strip()] = value.strip()
        # 解析参数到新字典中
        origin_dict = origin_dict['LANDSAT_METADATA_FILE']
        landsat_product_id = self.search_dict(origin_dict, 'LANDSAT_PRODUCT_ID', 'PRODUCT_CONTENTS')
        pattern = re.compile(r'(\w{4}_\w{4})_\d{6}_\d{8}_\d{8}_(\d{2}_\w{2})')
        match = pattern.search(landsat_product_id)
        product_name = match.group(1) + '_C' + match.group(2)
        product_key = self.get_product_key(product_name=product_name)
        if product_key is None:
            return None
        # 构造影像的path，Path应该是miniIO的上发布服务的路径, 格式化col和row，确保至少有3位，不足的话在前面补0
        col = self.search_dict(origin_dict, 'WRS_PATH', 'IMAGE_ATTRIBUTES').zfill(3)
        row = self.search_dict(origin_dict, 'WRS_ROW', 'IMAGE_ATTRIBUTES').zfill(3)
        path = os.path.join('Landsat/raw_scene/Landsat8/', col, row, landsat_product_id)
        if platform.system() == 'Windows':
            path = path.replace('\\', '/')
        UTM_Zone = self.search_dict(origin_dict, 'UTM_ZONE', 'LEVEL1_PROJECTION_PARAMETERS')
        if UTM_Zone is None:
            self.handle_error(f"UTM_ZONE not found in {file_path}.", False)
            return None
        crs = 'EPSG:326' + UTM_Zone
        cover_cloud = float(self.search_dict(origin_dict, 'CLOUD_COVER', 'IMAGE_ATTRIBUTES'))
        map_projection = self.search_dict(origin_dict, 'MAP_PROJECTION', 'LEVEL1_PROJECTION_PARAMETERS')
        upper_left_lat = float(self.search_dict(origin_dict, 'CORNER_UL_LAT_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        upper_left_long = float(self.search_dict(origin_dict, 'CORNER_UL_LON_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        upper_right_lat = float(self.search_dict(origin_dict, 'CORNER_UR_LAT_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        upper_right_long = float(self.search_dict(origin_dict, 'CORNER_UR_LON_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        lower_left_lat = float(self.search_dict(origin_dict, 'CORNER_LL_LAT_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        lower_left_long = float(self.search_dict(origin_dict, 'CORNER_LL_LON_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        lower_right_lat = float(self.search_dict(origin_dict, 'CORNER_LR_LAT_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        lower_right_long = float(self.search_dict(origin_dict, 'CORNER_LR_LON_PRODUCT', 'PROJECTION_ATTRIBUTES'))
        create_by = 'admin'
        create_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        phenomenon_time = self.search_dict(origin_dict, 'DATE_ACQUIRED', 'IMAGE_ATTRIBUTES')
        result_time = datetime.strptime(
            self.search_dict(origin_dict, 'DATE_PRODUCT_GENERATED', 'LEVEL1_PROCESSING_RECORD'),
            "%Y-%m-%dT%H:%M:%SZ")
        unit = 'meter'
        row_resolution = '30'
        col_resolution = '30'
        height = int(self.search_dict(origin_dict, 'REFLECTIVE_LINES', 'PROJECTION_ATTRIBUTES'))
        width = int(self.search_dict(origin_dict, 'REFLECTIVE_SAMPLES', 'PROJECTION_ATTRIBUTES'))
        # 用于存储最终结果的字典
        metadata_dict = {
            "product_key": product_key,
            "image_identification": landsat_product_id,
            'path': path,
            "crs": crs,
            "cover_cloud": cover_cloud,
            "map_projection": map_projection,
            "UTM_Zone": UTM_Zone,
            "upper_left_lat": upper_left_lat,
            "upper_left_long": upper_left_long,
            "upper_right_lat": upper_right_lat,
            "upper_right_long": upper_right_long,
            "lower_left_lat": lower_left_lat,
            "lower_left_long": lower_left_long,
            "lower_right_lat": lower_right_lat,
            "lower_right_long": lower_right_long,
            "create_by": create_by,
            "create_time": create_time,
            "phenomenon_time": phenomenon_time,
            "result_time": result_time,
            "unit": unit,
            "row_resolution": row_resolution,
            "col_resolution": col_resolution,
            "height": height,
            "width": width
        }
        return metadata_dict

    def initialize_metadata(self, metadata_file_path, default_band="B2"):
        if metadata_file_path.endswith('.txt'):
            result_dict = self.parse_MTL_txt(metadata_file_path)
            if result_dict is None:
                return None
        else:
            self.handle_error(f"Unsupported metadata file type: {metadata_file_path}", False)
            return None
        image_identification = result_dict['image_identification']
        band_file = image_identification + '_' + default_band
        tif_file = None
        if os.path.isfile(os.path.join(self.current_scene_dir, band_file + '.TIF')):
            tif_file = os.path.join(self.current_scene_dir, band_file + '.TIF')
        elif os.path.isfile(os.path.join(self.current_scene_dir, band_file + '.tif')):
            tif_file = os.path.join(self.current_scene_dir, band_file + '.tif')
        result_dict['tif_file'] = tif_file
        return result_dict

    def import_metadata(self, metadata_file_path, scene_dir_path, default_band=None):
        if default_band is None:
            default_band = "B2"
        self.current_scene_dir = scene_dir_path
        metadata_dict = self.initialize_metadata(metadata_file_path, default_band=default_band)
        if metadata_dict is not None:
            self.insert_to_database(metadata_dict)
        else:
            self.handle_error(f'init metadata failed. {metadata_file_path}', False)
        if self.clean_scene_file:
            if os.path.exists(self.current_scene_dir):
                shutil.rmtree(self.current_scene_dir)
        elif metadata_dict is None and self.clean_ignore_scene:
            if os.path.exists(self.current_scene_dir):
                shutil.rmtree(self.current_scene_dir)
        pass

    def import_metadata_multi(self):
        if self.metadata_input is None:
            self.handle_error("Metadata input list is None. Please initialize metadata input list first.")
            return
        metadata_dir_list = get_file_or_dir(self.metadata_input, 'dirs', None)
        for current_meta_input in metadata_dir_list:
            txt_files = get_file_or_dir(current_meta_input, 'all_files', ['.txt', '.TXT'])
            if txt_files:
                for txt_file in txt_files:
                    # 获取文件名和扩展名
                    file_name, file_extension = os.path.splitext(os.path.basename(txt_file))
                    if file_name.endswith('_MTL'):
                        self.import_metadata(txt_file, current_meta_input)
            else:
                self.handle_error(f"No XML file found in {current_meta_input}.", False)
                continue
        pass


if __name__ == '__main__':
    meta_input_list = r'D:/Desktop/sentinel2'
    importer = LandsatMetadataImporter(meta_input_list, db_host='YOUR_DB_HOST', db_port=3306,
                                       db_user='YOUR_DB_USER', db_name='YOUR_DB_NAME', db_password='YOUR_DB_PASSWORD')
    importer.import_metadata('/mnt/storage/oge_data/Landsat8_new/LC08_L1TP_C02_T1'
                             '/LC08_L1TP_002070_20190105_20200829_02_T1'
                             '/LC08_L1TP_002070_20190105_20200829_02_T1_MTL.txt',
                             '/mnt/storage/oge_data/Landsat8_new/LC08_L1TP_C02_T1'
                             '/LC08_L1TP_002070_20190105_20200829_02_T1/')
    # importer.import_metadata_multi()
