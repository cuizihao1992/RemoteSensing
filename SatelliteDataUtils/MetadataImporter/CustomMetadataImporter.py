import logging
import shutil
from datetime import datetime
import os
import re
import xml.etree.ElementTree as ElementTree
from SatelliteDataUtils.MetadataImporter.BaseMetadataImporter import BaseMetadataImporter
from osgeo import gdal, osr
import platform
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir
from psycopg import OperationalError

class CustomMetadataImporter(BaseMetadataImporter):
    def __init__(self, metadata_input, product_key=None, db_host=None, db_port=None, db_user=None, db_password=None, db_name=None,
                 log_filename='Meta_debug.log', enable_logging=True, log_level=logging.INFO):
        super(CustomMetadataImporter, self).__init__(metadata_input, log_filename, enable_logging, log_level,
                                                       db_host, db_port, db_user, db_password, db_name)
        self.product_key = product_key

    def get_product_name(self, product_key):
        retries = 0
        while retries < self.max_retries:
            try:
                with self.conn.cursor() as cursor:
                    sql_query = "SELECT name FROM oge_data_resource_product WHERE id = %s"
                    cursor.execute(sql_query, (product_key,))
                    result = cursor.fetchone()
                    if result is not None:
                        product_key = result[0]
                    else:
                        error_message = f"Product key not found for product name: {product_key}"
                        product_key = None
                        self.log_warning(error_message)
                return product_key
            except OperationalError as e:
                # 捕获连接异常，重新连接数据库
                self.log_warning(f"OperationalError: {str(e)}. Reconnecting to the database...")
                self.conn.connect()  # 重新连接数据库
                retries += 1
            except Exception as e:
                self.conn.rollback()
                error_message = f"Error during insertion: {e}"
                self.handle_error(error_message, False)
                retries += 1
        if retries >= self.max_retries:
            self.handle_error(f"Max retries reached. Failed to get product key", False)
            return ''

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

    def initialize_metadata(self, tif_path, s3_path,
                            row_resolution, col_resolution, image_identification=None, product_key=None):
        # 获取EPSG
        epsg_code = '4326'
        # dataset = gdal.Open(tif_path, gdal.GA_ReadOnly)
        # try:
        #     projection = dataset.GetProjection()
        #     srs = osr.SpatialReference()
        #     srs.ImportFromWkt(projection)
        #     epsg_code = srs.GetAttrValue("AUTHORITY", 1)
        # except Exception as e:
        #     self.handle_error(f"initialize_metadata error: Unable to get EPSG code. {str(e)}, use default 4326", False)
        #     epsg_code = '4326'

        if product_key is None:
            if self.product_key is None:
                self.handle_error(f"initialize_metadata error: product_key is None", False)
                return None
            product_key = self.product_key
        if image_identification is None:
            image_identification = os.path.basename(tif_path)
        phenomenon_time = '2019-11-08 00:00:00'
        result_time = '2019-11-08 00:00:00'
        crs = 'EPSG:' + str(epsg_code)
        map_projection = None
        cover_cloud = None
        UTM_Zone = None
        create_by = 'admin'
        create_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        corner_dict = self.get_corner_coordinates(tif_file_path=tif_path)
        if corner_dict is None:
            self.handle_error(f"initialize_metadata error: "
                              f"Unable to get corner coordinates for {image_identification}", False)
            return None
        upper_left_lat, upper_left_long = corner_dict['upper_left_lat'], corner_dict['upper_left_long']
        upper_right_lat, upper_right_long = corner_dict['upper_right_lat'], corner_dict['upper_right_long']
        lower_left_lat, lower_left_long = corner_dict['lower_left_lat'], corner_dict['lower_left_long']
        lower_right_lat, lower_right_long = corner_dict['lower_right_lat'], corner_dict['lower_right_long']
        unit = 'meter'
        height = None
        width = None
        result_dict = {
            "product_key": product_key,
            "image_identification": image_identification,
            'path': s3_path,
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
            "tif_file": tif_path
        }
        return result_dict

    def import_metadata(self, tif_path, s3_path='', product_key=None, image_identification=None,
                        row_resolution=15, col_resolution=15):
        if platform.system() == 'Windows':
            s3_path = s3_path.replace('\\', '/')
        metadata_dict = self.initialize_metadata(tif_path=tif_path,
                                                 s3_path=s3_path,
                                                 image_identification=image_identification,
                                                 row_resolution=row_resolution,
                                                 col_resolution=col_resolution)
        if metadata_dict is None:
            self.handle_error(f'initialize_metadata error: '
                              f'Unable to initialize metadata for {os.path.basename(tif_path)}', False)
            return None
        self.insert_to_database(metadata_dict, True)
        return 'success'

    def import_metadata_multi(self):
        if self.metadata_input is None:
            self.handle_error("Metadata input list is None. Please initialize metadata input list first.")
            return
        metadata_file_list = get_file_or_dir(self.metadata_input, 'all_files', ['.tif'])
        for current_file in metadata_file_list:
            self.import_metadata(current_file)


if __name__ == '__main__':
    meta_input_list = r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils\MetadataImporter'
    importer = CustomMetadataImporter(meta_input_list, db_host='YOUR_DB_HOST', db_port=6002,
                                        db_user='YOUR_DB_USER', db_name='YOUR_DB_NAME', db_password='YOUR_DB_PASSWORD')
    importer.import_metadata_multi()