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


class ModisMetadataImporter(BaseMetadataImporter):
    def __init__(self, metadata_input, db_host=None, db_port=None, db_user=None, db_password=None, db_name=None,
                 log_filename='Meta_debug.log', enable_logging=True, log_level=logging.INFO,
                 clean_scene_file=False):
        super(ModisMetadataImporter, self).__init__(metadata_input, log_filename, enable_logging, log_level,
                                                    db_host, db_port, db_user, db_password, db_name)
        self.clean_scene_file = clean_scene_file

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
            "width": col,
            "height": row
        }
        return result_dict

    def parse_xml_tree(self, xml_file_path):
        try:
            tree = ElementTree.parse(xml_file_path)
            tree_root = tree.getroot()
            return tree_root
        except Exception as e:
            self.handle_error(f"Error parsing XML tree from {xml_file_path}. {str(e)}", False)
            return None

    def initialize_metadata(self, tree_root, current_scene_path, default_band="NDVI"):
        default_band_list = default_band.split('|')
        default_band = None
        for band in default_band_list:
            identification = os.path.basename(current_scene_path)
            test_path = os.path.join(current_scene_path, identification + f'_{band}.tif')
            if os.path.exists(test_path) and os.path.isfile(test_path):
                default_band = band
                break
        if default_band is None:
            self.handle_error(f"Not found {default_band} band file in {current_scene_path}.", False)
            return None
        if tree_root is None:
            self.handle_error("XML tree root is None. Please parse XML tree first.", False)
            return None
        RangeBeginningDate = tree_root.find("GranuleURMetaData/RangeDateTime/RangeBeginningDate")
        if RangeBeginningDate is None:
            self.handle_error("initialize_metadata error: Unable to get RangeBeginningDate from XML tree.",
                              False)
            return None
        RangeBeginningTime = tree_root.find("GranuleURMetaData/RangeDateTime/RangeBeginningTime")
        if RangeBeginningTime is None:
            self.handle_error("initialize_metadata error: Unable to get RangeBeginningTime from XML tree.",
                              False)
            return None
        sensing_time_datetime = datetime.strptime(RangeBeginningDate.text + ' ' + RangeBeginningTime.text,
                                                  '%Y-%m-%d %H:%M:%S.%f')

        RangeEndingDate = tree_root.find("GranuleURMetaData/RangeDateTime/RangeEndingDate")
        if RangeEndingDate is None:
            self.handle_error("initialize_metadata error: Unable to get RangeEndingDate from XML tree.",
                              False)
            return None
        RangeEndingTime = tree_root.find("GranuleURMetaData/RangeDateTime/RangeEndingTime")
        if RangeEndingTime is None:
            self.handle_error("initialize_metadata error: Unable to get RangeEndingTime from XML tree.",
                              False)
            return None
        archiving_time_datetime = datetime.strptime(RangeEndingDate.text + ' ' + RangeEndingTime.text,
                                                    '%Y-%m-%d %H:%M:%S.%f')
        cloudy_percentage_element = tree_root.find("GranuleURMetaData/MeasuredParameter")
        for Container in cloudy_percentage_element.findall("MeasuredParameterContainer"):
            if default_band in Container.find("ParameterName").text:
                cloudy_percentage_element = Container.find("QAStats/QAPercentCloudCover")
                break
        else:
            cloudy_percentage_element = None
        cover_cloud = cloudy_percentage_element.text if cloudy_percentage_element is not None else None
        map_projection = None
        crs = 'EPSG:4326'
        UTM_Zone = None

        pattern = re.compile(r'^(\w{7})\.\w(\d{4})(\d{3})\.\w+\.\w+\.\d{13}')
        match = pattern.search(os.path.basename(current_scene_path))
        product_name = match.group(1)
        year = match.group(2)
        day = match.group(3)
        scene_name = os.path.basename(current_scene_path)
        path = os.path.join('Modis', product_name, year, day, scene_name)
        if platform.system() == 'Windows':
            path = path.replace('\\', '/')
        product_key = self.get_product_key(product_name=product_name)
        if product_key is None:
            return None
        image_identification = os.path.basename(current_scene_path)
        phenomenon_time = sensing_time_datetime.strftime('%Y-%m-%d %H:%M:%S')
        result_time = archiving_time_datetime.strftime('%Y-%m-%d %H:%M:%S')
        create_by = 'admin'
        create_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        corner_dict = self.get_corner_coordinates(os.path.join(current_scene_path,
                                                               image_identification + f'_{default_band}.tif'))
        if corner_dict is None:
            self.handle_error(f"initialize_metadata error: "
                              f"Unable to get corner coordinates for {image_identification}", False)
            return None
        width = corner_dict['width']
        height = corner_dict['height']
        upper_left_lat, upper_left_long = corner_dict['upper_left_lat'], corner_dict['upper_left_long']
        upper_right_lat, upper_right_long = corner_dict['upper_right_lat'], corner_dict['upper_right_long']
        lower_left_lat, lower_left_long = corner_dict['lower_left_lat'], corner_dict['lower_left_long']
        lower_right_lat, lower_right_long = corner_dict['lower_right_lat'], corner_dict['lower_right_long']
        unit = 'meter'
        row_resolution = 250
        col_resolution = 250

        result_dict = {
            "product_key": product_key,
            "image_identification": image_identification,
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
            "width": width,
            "tif_file": os.path.join(current_scene_path, image_identification + '_' + default_band + '.tif'),
            "scale": 16
        }
        return result_dict

    def import_metadata(self, xml_file_path, current_scene_path, default_band=None):
        tree_root = self.parse_xml_tree(xml_file_path)
        if tree_root is None:
            return None
        if default_band is None:
            default_band = 'NDVI'
        metadata_dict = self.initialize_metadata(tree_root=tree_root, current_scene_path=current_scene_path,
                                                 default_band=default_band)
        if metadata_dict is None:
            self.handle_error(f'initialize_metadata error: '
                              f'Unable to initialize metadata for '
                              f'{os.path.basename(current_scene_path)}', False)
            return None
        self.insert_to_database(metadata_dict)
        if self.clean_scene_file:
            shutil.rmtree(current_scene_path)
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
    importer = ModisMetadataImporter(meta_input_list, db_host='YOUR_DB_HOST', db_port=3306,
                                     db_user='YOUR_DB_USER', db_name='YOUR_DB_NAME', db_password='YOUR_DB_PASSWORD')

    importer.import_metadata(xml_file_path=r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils'
                                           r'\Downloader\modis\MOD13Q1.A2022001.h30v06.061.2022018212605.hdf.xml',
                             current_scene_path=
                             r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils\Converter'
                             r'\modis_cog\MOD13Q1.A2022001.h30v06.061.2022018212605')
    # importer.import_metadata_multi()
