import logging
import shutil
from datetime import datetime
import os
import re
import xml.etree.ElementTree as ElementTree
from SatelliteDataUtils.MetadataImporter.BaseMetadataImporter import BaseMetadataImporter
from osgeo import gdal
import platform
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir

class SentinelMetadataImporter(BaseMetadataImporter):
    def __init__(self, metadata_input, db_host=None, db_port=None, db_user=None, db_password=None, db_name=None,
                 log_filename='Meta_debug.log', enable_logging=True, log_level=logging.INFO,
                 cog_scene_dir='./', product_level='ARD'):
        super(SentinelMetadataImporter, self).__init__(metadata_input, log_filename, enable_logging, log_level,
                                                       db_host, db_port, db_user, db_password, db_name)
        self.product_level = product_level  # 产品级别 分析就绪数据ARD
        self.cog_scene_dir = cog_scene_dir  # COG文件的场景目录
        self.tree_root = None

    def get_corner_coordinates(self, tif_file_path):
        """
        获取给定影像文件的四个角点的经纬度坐标
        :param tif_file_path: 影像文件的路径
        :return: 四个角点的经纬度坐标，格式为 (upper_left_lat, upper_left_long, upper_right_lat, upper_right_long,
                                        lower_left_lat, lower_left_long, lower_right_lat, lower_right_long)
        """
        # 打开影像数据集
        dataset = gdal.Open(tif_file_path, gdal.GA_ReadOnly)
        if dataset is None:
            self.handle_error(f"get_corner_coordinates error: Unable to open file: {tif_file_path}", False)
            # 处理数据集打开失败的情况
            return None
        geo_information = dataset.GetGeoTransform()
        col = dataset.RasterXSize  # 行数
        row = dataset.RasterYSize  # 列数

        # 获取影像的四个角点的像素坐标
        top_left_corner = [0, 0]  # 左上角
        bottom_left_corner = [col, 0]  # 左下角
        top_right_corner = [0, row]  # 右上角
        bottom_right_corner = [col, row]  # 右下角

        # 计算四个角点的经纬度坐标
        def calculate_lat_long(corner):
            x = geo_information[0] + corner[0] * geo_information[1] + corner[1] * geo_information[2]
            y = geo_information[3] + corner[0] * geo_information[4] + corner[1] * geo_information[5]
            # 检查经纬度是否在合理范围内，若不在范围内或为非浮点数，则使用xy2_lonlat函数转换
            if -180 <= x <= 180 and -90 <= y <= 90 and isinstance(x, float):
                return y, x
            else:
                return self.project_to_geographic(dataset, x, y)

        upper_left = calculate_lat_long(top_left_corner)
        upper_right = calculate_lat_long(bottom_left_corner)
        lower_left = calculate_lat_long(top_right_corner)
        lower_right = calculate_lat_long(bottom_right_corner)

        if upper_left is None or upper_right is None or lower_left is None or lower_right is None:
            self.handle_error(f'calculate_lat_long error: '
                              f'Unable to calculate corner coordinates for {tif_file_path}', False)
            return None

        # 以字典形式返回结果
        result_dict = {
            "upper_left_lat": upper_left[0],
            "upper_left_long": upper_left[1],
            "upper_right_lat": upper_right[0],
            "upper_right_long": upper_right[1],
            "lower_left_lat": lower_left[0],
            "lower_left_long": lower_left[1],
            "lower_right_lat": lower_right[0],
            "lower_right_long": lower_right[1],
        }
        return result_dict

    def parse_xml_tree(self, xml_file_path):
        try:
            tree = ElementTree.parse(xml_file_path)
            self.tree_root = tree.getroot()
            return 'success'
        except Exception as e:
            self.handle_error(f"Error parsing XML tree from {xml_file_path}. {str(e)}", False)
            return None

    def initialize_metadata(self, default_band="B1"):
        if self.tree_root is None:
            self.handle_error("XML tree root is None. Please parse XML tree first.", False)
            return None

        # 读取各项元数据
        pattern = re.compile(r'^(\w{3})_\w{3}_\w\d+(\.\d+)?_\w\d+(\.\d+)?_\d{8}_\w{3}\d{10}-\d')
        match = pattern.search(os.path.basename(self.cog_scene_dir))
        if match is None:
            self.handle_error(f"initialize_metadata error: "
                              f"Unable to match scene name from {os.path.basename(self.cog_scene_dir)}", False)
            return None
        product_type = match.group(1)
        product_name = f'{product_type}_{self.product_level}_WFV_EO'
        product_key = self.get_product_key(product_name=product_name)
        if product_key is None:
            self.log_progress(f"Product key not found for {product_name}.")
            return None
        image_identification = match.group(0)
        phenomenon_time = self.tree_root.findtext('.//ReceiveTime')
        result_time = self.tree_root.findtext('.//ProduceTime')
        cloudy_percentage = self.tree_root.findtext('.//CloudPercent')
        map_projection = self.tree_root.findtext('.//MapProjection')
        UTM_Zone = self.tree_root.findtext('.//ZoneNo')
        row_resolution = float(self.tree_root.findtext('.//ImageGSD'))
        col_resolution = float(self.tree_root.findtext('.//ImageGSD'))
        create_by = 'admin'
        create_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        unit = 'meter'
        crs = 'EPSG:4326'
        # 使用正则表达式筛选符合条件的文件
        tif_file = os.path.join(self.cog_scene_dir, image_identification + '_' + default_band + '.tif')
        # 处理文件
        corner_dict = self.get_corner_coordinates(tif_file)
        if corner_dict is None:
            self.handle_error(f"initialize_metadata error: "
                              f"Unable to get corner coordinates for {image_identification}", False)
            return None
        upper_left_lat, upper_left_long = corner_dict['upper_left_lat'], corner_dict['upper_left_long']
        upper_right_lat, upper_right_long = corner_dict['upper_right_lat'], corner_dict['upper_right_long']
        lower_left_lat, lower_left_long = corner_dict['lower_left_lat'], corner_dict['lower_left_long']
        lower_right_lat, lower_right_long = corner_dict['lower_right_lat'], corner_dict['lower_right_long']
        # 获取影像的高度和宽度
        width, height = self.fetch_tif_width_height(tif_file)
        path = os.path.join('GF', product_type, product_name, image_identification)
        if platform.system() == 'Windows':
            path = path.replace('\\', '/')
        # 构造元数据字典
        result_dict = {
            "product_key": product_key,
            "image_identification": image_identification,
            'path': path,
            "crs": crs,
            "cover_cloud": cloudy_percentage,
            "map_projection": map_projection,
            "UTM_Zone": UTM_Zone,
            "upper_left_lat": float(upper_left_lat),
            "upper_left_long": float(upper_left_long),
            "upper_right_lat": float(upper_right_lat),
            "upper_right_long": float(upper_right_long),
            "lower_left_lat": float(lower_left_lat),
            "lower_left_long": float(lower_left_long),
            "lower_right_lat": float(lower_right_lat),
            "lower_right_long": float(lower_right_long),
            "create_by": create_by,
            "create_time": create_time,
            "phenomenon_time": phenomenon_time,
            "result_time": result_time,
            "unit": unit,
            "row_resolution": row_resolution,
            "col_resolution": col_resolution,
            "height": height,
            "width": width,
            "tif_file": tif_file
        }
        return result_dict

    def import_metadata(self, xml_file_path, cog_scene_dir, default_band=None):
        res = self.parse_xml_tree(xml_file_path)
        if res is None:
            return None
        if default_band is None:
            default_band = "B1"
        self.cog_scene_dir = cog_scene_dir
        metadata_dict = self.initialize_metadata(default_band=default_band)
        if metadata_dict is None:
            self.handle_error(f'initialize_metadata error: '
                              f'Unable to initialize metadata for {scene_name}', False)
            return None
        self.insert_to_database(metadata_dict)
        return 'success'

    def import_metadata_multi(self):
        if self.metadata_input is None:
            self.handle_error("Metadata input list is None. Please initialize metadata input list first.")
            return
        metadata_dir_list = get_file_or_dir(self.metadata_input, 'dirs', None)
        for current_meta_input in metadata_dir_list:
            xml_path = get_file_or_dir(current_meta_input, 'all_files', ['.xml'])
            if xml_path:
                xml_path = xml_path[0]
            else:
                self.handle_error(f"No XML file found in {current_meta_input}.", False)
                continue
            self.import_metadata(xml_path, current_meta_input)
        pass


if __name__ == '__main__':
    meta_input_list = r'D:/Desktop/sentinel2'
    importer = SentinelMetadataImporter(meta_input_list, db_host='YOUR_DB_HOST', db_port=13768,
                                        db_user='YOUR_DB_USER', db_name='YOUR_DB_NAME', db_password='YOUR_DB_PASSWORD')
    importer.import_metadata(xml_file_path=r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils'
                                           r'\GaoFen\GF6_WFV_E122.4_N24.7_20230629_L1A1420328731'
                                           r'\GF6_WFV_E122.4_N24.7_20230629_L1A1420328731.xml',
                             cog_scene_dir=r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils'
                                           r'\Converter\GaoFen_cog'
                                           r'\GF6_WFV_E122.4_N24.7_20230629_L1A1420328731-1',
                             default_band='B1')
