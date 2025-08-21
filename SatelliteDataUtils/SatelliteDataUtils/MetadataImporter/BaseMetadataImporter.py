import time
from osgeo import gdal, osr
import psycopg
from abc import ABC, abstractmethod

from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_make_dir
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
import logging
import os
import base64
import cv2
from SatelliteDataUtils.MetadataImporter.SQLConnector.BaseSQLConnector import BaseSQLConnector


class BaseMetadataImporter(BaseLogger, ABC):
    def __init__(self, metadata_input, log_filename='Meta_debug.log', enable_logging=True, log_level=logging.INFO,
                 db_host=None, db_port=None, db_user=None, db_password=None, db_name=None):
        self.db_host = db_host
        self.db_port = db_port
        self.db_user = db_user
        self.db_password = db_password
        self.db_name = db_name
        self.metadata_input = metadata_input
        self.max_retries = 3
        self.clean_img_cache = False
        super(BaseMetadataImporter, self).__init__(log_filename, enable_logging, log_level)
        self.conn = BaseSQLConnector(db_host, db_user, db_password, db_name, db_port,
                                     log_filename=log_filename, enable_logging=enable_logging, log_level=log_level)
        self.update_sequence = False

    @staticmethod
    def images_base64(image_input_path):
        image = open(image_input_path, "rb")
        image_bytes = image.read()
        image_base64 = base64.b64encode(image_bytes)
        if isinstance(image_base64, bytes):
            image_base64 = str(image_base64, encoding='utf-8')
        image.close()
        base64_str = 'data:image/png;base64,' + image_base64
        return base64_str

    def resampling_tif(self, input_file, output_file, scale):
        dataset = gdal.Open(input_file, gdal.GA_ReadOnly)
        band_count = dataset.RasterCount  # 获取波段数
        if band_count == 0:
            self.handle_error(f"No band found in the input file: {input_file}", False)
            return None
        if scale <= 0:
            self.handle_error(f"{input_file} Invalid scale value: {scale}")
            return None
        cols = dataset.RasterXSize  # 获取列数（宽度）
        rows = dataset.RasterYSize  # 获取行数（高度）
        cols = int(cols / scale)  # 计算新列数，根据缩放比例计算
        rows = int(rows / scale)  # 计算新行数，根据缩放比例计算
        geo_transfer = list(dataset.GetGeoTransform())  # 获取地理变换参数
        if len(geo_transfer) < 6:
            self.handle_error(f"Invalid geo_transform: {geo_transfer}", False)
            return None
        geo_transfer[1] = geo_transfer[1] * scale  # 像元宽度变为原来的1/scale倍
        geo_transfer[5] = geo_transfer[5] * scale  # 像元高度变为原来的1/scale倍
        try:
            # 获取第一个波段的数据类型（用于新影像的创建）
            band1 = dataset.GetRasterBand(1)
            data_type = band1.DataType
            # 创建新影像
            target = dataset.GetDriver().Create(output_file, xsize=cols, ysize=rows, bands=band_count,
                                                eType=data_type)
            target.SetProjection(dataset.GetProjection())  # 设置投影坐标
            target.SetGeoTransform(geo_transfer)  # 设置地理变换参数
            total = band_count + 1
            for index in range(1, total):
                # 读取波段数据
                data = dataset.GetRasterBand(index).ReadAsArray(buf_xsize=cols, buf_ysize=rows)
                out_band = target.GetRasterBand(index)
                if dataset.GetRasterBand(index).GetNoDataValue() is not None:
                    out_band.SetNoDataValue(dataset.GetRasterBand(index).GetNoDataValue())
                # 写入数据到新影像中
                out_band.WriteArray(data)
                out_band.FlushCache()
                out_band.ComputeBandStats(False)  # 计算统计信息
            self.log_progress(f"Resampling completed: {output_file}")
            return band_count
        except Exception as e:
            self.handle_error(f"{input_file} error during resampling: {str(e)}", False)
            return None
        finally:
            del dataset
            del target

    @staticmethod
    def create_preview_or_thumb_png(band_count, input_file, output_file):
        def auto_contrast_adjust(img_ins):
            img_ins = cv2.convertScaleAbs(img_ins, alpha=(255.0 / 65535.0))
            # 直方图均衡化自动调整
            equalized_img = cv2.equalizeHist(img_ins)
            return equalized_img

        if band_count == 1:  # 如果只有1个波段，执行对比度和亮度调整，并生成PNG缩略图
            img = cv2.imread(input_file, 2)  # 读取单波段灰度图像 原深度,单通道
            img = auto_contrast_adjust(img)  # 调整对比度和亮度
            cv2.imwrite(output_file, img)  # 保存为PNG格式的缩略图
        else:  # 如果有多个波段，将影像转换为PNG格式
            options = gdal.TranslateOptions(format='PNG')  # 设置转换选项为PNG格式
            gdal.Translate(output_file, input_file, options=options)  # 转换影像并保存为PNG格式

    def create_preview_or_thumb(self, input_file, output_dir, scale):
        """
        :param input_file: 输入的TIF文件路径
        :param output_dir: 输出的PNG目录路径
        :param scale:  下采样缩放比例值
        :return: 输出的PNG文件路径
        """
        if not os.path.exists(output_dir):  # 如果目录不存在，创建目录
            safe_make_dir(output_dir)
        filename = os.path.basename(input_file)
        subsampling_file = os.path.join(output_dir, filename.split('.')[0] + '_subsampling.TIF')
        # 调用resampling函数，生成下采样后的tif文件
        band_count = self.resampling_tif(input_file, subsampling_file, scale)
        if band_count is None:
            return None
        preview_png = os.path.join(output_dir, filename.split(".")[0] + "_preview.png")
        # 将下采样tif文件转换为png文件。
        self.create_preview_or_thumb_png(band_count, subsampling_file, preview_png)
        # 删除中间生成的临时文件
        if os.path.exists(subsampling_file):
            os.remove(subsampling_file)
        return preview_png

    def import_preview_or_thumb(self, input_file, scale, image_id=None, option=None):
        if not os.path.exists(input_file) or not os.path.isfile(input_file):
            self.handle_error(f"File not found: {input_file}", False)
            return None
        output_dir = os.path.dirname(input_file)
        output_png = self.create_preview_or_thumb(input_file, output_dir, scale)
        if output_png is None:
            return None
        img_base64_str = self.images_base64(output_png)
        retries = 0
        while retries < self.max_retries:
            try:
                with self.conn.cursor() as cursor:
                    if option == 'preview' or scale <= 32:  # preview 级别
                        sql_query = f"SELECT * FROM oge_image_preview WHERE image_id = %s"
                    else:  # thumb 级别
                        sql_query = f"SELECT * FROM oge_image_thumb WHERE image_id = %s"
                    cursor.execute(sql_query, (image_id,))
                    result = cursor.fetchone()
                    if result is None:  # 不存在已有的缩略图记录，插入
                        if option == 'preview' or scale <= 32:  # preview 级别
                            insert_query = "INSERT INTO oge_image_preview (image_id, preview) VALUES (%s, %s)"
                        else:  # 存在已有的缩略图，更新
                            insert_query = "INSERT INTO oge_image_thumb (image_id, thumb) VALUES (%s, %s)"
                        cursor.execute(insert_query, (image_id, img_base64_str))
                        self.conn.commit()
                        if cursor.rowcount > 0:
                            self.log_progress(
                                f'Image data inserted successfully. Image ID: {image_id}, Scale: {scale}.')
                        if self.clean_img_cache:
                            os.remove(output_png)
                    else:
                        if option == 'preview' or scale <= 32:  # preview 级别
                            update_query = "UPDATE oge_image_preview set preview = %s where image_id = %s"
                        else:
                            update_query = "UPDATE oge_image_thumb set thumb = %s where image_id = %s"
                        cursor.execute(update_query, (img_base64_str, image_id))
                        self.conn.commit()
                        if cursor.rowcount > 0:
                            self.log_progress(f'Image data updated successfully. Image ID: {image_id}, Scale: {scale}.')
                        if self.clean_img_cache:
                            os.remove(output_png)
                self.log_progress(f"{option} - image_id: {image_id} successfully create image base64 into database")
                return 'success'
            except psycopg.OperationalError as e:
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
            self.handle_error(f"Max retries reached. Failed to import_preview_or_thumb", False)
            return None

    def project_to_geographic(self, source_pcs, x_coordinate, y_coordinate):
        try:
            # Create the source projection coordinate system object
            source_srs = osr.SpatialReference()
            # Set the source projection coordinate system
            # Use if the input is the EPSG code of the original image's projection
            source_srs.ImportFromWkt(source_pcs.GetProjection())
            # Use if the input is the dataset of the original image
            # Create the target geographic coordinate system object (WGS84, EPSG:4326)
            target_srs = osr.SpatialReference()
            target_srs.ImportFromEPSG(4326)  # WGS84
            # Create the coordinate transformation object
            coordinate_transform = osr.CoordinateTransformation(source_srs, target_srs)
            # Perform the coordinate transformation
            transformed_coords = coordinate_transform.TransformPoint(x_coordinate, y_coordinate)
            return transformed_coords[:2]  # (lat, lon)
        except Exception as e:
            self.handle_error(f"Error during coordinate transformation: {str(e)}", False)
            return None

    def fetch_tif_width_height(self, tif_file):
        try:
            dataset = gdal.Open(tif_file, gdal.GA_ReadOnly)
            if dataset is None:
                self.handle_error(f"Failed to open tif file: {tif_file}", False)
                return None
            width = dataset.RasterXSize
            height = dataset.RasterYSize
            return width, height
        except Exception as e:
            self.handle_error(f"Error during fetching tif height and width: {str(e)}", False)
            return None

    def get_max_id(self, table_name):
        retries = 0
        while retries < self.max_retries:
            try:
                with self.conn.cursor() as cursor:
                    sql_query = f"SELECT max(image_id) FROM {table_name}"
                    cursor.execute(sql_query)
                    result = cursor.fetchone()
                    if result is not None:
                        max_id = int(result[0])
                    else:
                        info_message = f"No records found in table: {table_name}"
                        self.log_progress(info_message)
                        max_id = 0
                    return max_id
            except psycopg.OperationalError as e:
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
            self.handle_error(f"Max retries reached. Failed to get_max_id", False)
            return None
        pass

    def get_product_key(self, product_name):
        retries = 0
        while retries < self.max_retries:
            try:
                with self.conn.cursor() as cursor:
                    sql_query = "SELECT id FROM oge_data_resource_product WHERE name = %s"
                    cursor.execute(sql_query, (product_name,))
                    result = cursor.fetchone()
                    if result is not None:
                        product_key = result[0]
                    else:
                        error_message = f"Product key not found for product name: {product_name}"
                        product_key = None
                        self.log_warning(error_message)
                return product_key
            except psycopg.OperationalError as e:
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

    @abstractmethod
    def import_metadata(self, **kwargs):
        pass
        # 实际的元数据导入代码

    def insert_to_database(self, metadata_dict, create_preview_or_thumb=True):
        if metadata_dict is None:
            self.handle_error("Metadata dict is None. Please initialize metadata dict first.")
            return None
        if not isinstance(metadata_dict, dict):
            self.handle_error("Metadata dict is not a dict. Please initialize metadata dict first.")
            return None
        if self.conn is None:
            self.handle_error("Database connection is None. Please initialize database connection first.")
            return None
        product_key = metadata_dict['product_key']
        image_identification = metadata_dict['image_identification']
        path = metadata_dict['path']
        crs = metadata_dict['crs']
        cover_cloud = metadata_dict['cover_cloud']
        map_projection = metadata_dict['map_projection']
        UTM_Zone = metadata_dict['UTM_Zone']
        upper_left_lat = metadata_dict['upper_left_lat']
        upper_left_long = metadata_dict['upper_left_long']
        upper_right_lat = metadata_dict['upper_right_lat']
        upper_right_long = metadata_dict['upper_right_long']
        lower_left_lat = metadata_dict['lower_left_lat']
        lower_left_long = metadata_dict['lower_left_long']
        lower_right_lat = metadata_dict['lower_right_lat']
        lower_right_long = metadata_dict['lower_right_long']
        create_by = metadata_dict['create_by']
        create_time = metadata_dict['create_time']
        phenomenon_time = metadata_dict['phenomenon_time']
        result_time = metadata_dict['result_time']
        unit = metadata_dict['unit']
        row_resolution = metadata_dict['row_resolution']
        col_resolution = metadata_dict['col_resolution']
        height = metadata_dict['height']
        width = metadata_dict['width']
        if 'scale' in metadata_dict:
            scale = metadata_dict['scale']
        else:
            scale = 32
        retries = 0
        while retries < self.max_retries:
            try:
                with self.conn.cursor() as cursor:
                    # noinspection SqlResolve
                    sql_query = '''SELECT image_id FROM oge_image WHERE image_identification = %s'''
                    cursor.execute(sql_query, (image_identification,))
                    result = cursor.fetchone()
                    if result:
                        image_id = result[0]
                        self.log_warning(f"image_identification: {image_identification} "
                                         f"already exists in database. Update metadata.")
                        update_by = create_by
                        update_time = create_time
                        # noinspection SqlResolve
                        sql_query = '''
                                            UPDATE oge_image
                                            SET 
                                                product_key = %s, path = %s, crs = %s,
                                                cover_cloud = %s, map_projection = %s, utm_zone = %s,
                                                upper_left_lat = %s, upper_left_long = %s, upper_right_lat = %s,
                                                upper_right_long = %s, lower_left_lat = %s, lower_left_long = %s,
                                                lower_right_lat = %s, lower_right_long = %s, update_by = %s,
                                                update_time = %s, phenomenon_time = %s, result_time = %s,
                                                unit = %s, row_resolution = %s, col_resolution = %s,
                                                height = %s, width = %s
                                            WHERE image_identification = %s
                                        '''
                        values = [
                            product_key, path, crs, cover_cloud, map_projection,
                            UTM_Zone, upper_left_lat, upper_left_long,
                            upper_right_lat, upper_right_long, lower_left_lat, lower_left_long,
                            lower_right_lat, lower_right_long, update_by, update_time, phenomenon_time, result_time,
                            unit, row_resolution, col_resolution, height, width, image_identification
                        ]
                        cursor.execute(sql_query, values)
                    else:
                        if self.update_sequence:
                            self.log_warning(f'Start updating sequence...')
                            update_sequence_query = """
                                SELECT setval('oge_image_id_seq', (SELECT COALESCE(MAX(image_id), 1) FROM oge_image));
                                """
                            cursor.execute(update_sequence_query)
                            self.conn.commit()  # 提交事务
                            self.update_sequence = False
                        # noinspection SqlResolve
                        sql_query = '''
                                                        INSERT INTO oge_image
                                                        (product_key, image_identification, path, crs, cover_cloud, map_projection, 
                                                        utm_zone, upper_left_lat, upper_left_long, upper_right_lat, upper_right_long, 
                                                        lower_left_lat, lower_left_long,  lower_right_lat, lower_right_long, 
                                                        create_by, create_time, phenomenon_time, result_time, 
                                                        unit, row_resolution, col_resolution, height, width) 
                                                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 
                                                        %s, %s, %s, %s, %s)
                                                    '''
                        values = [
                            product_key, image_identification, path, crs, cover_cloud, map_projection,
                            UTM_Zone, upper_left_lat, upper_left_long,
                            upper_right_lat, upper_right_long, lower_left_lat, lower_left_long,
                            lower_right_lat, lower_right_long, create_by, create_time, phenomenon_time, result_time,
                            unit, row_resolution, col_resolution, height, width
                        ]

                        cursor.execute(sql_query, values)
                        self.conn.commit()
                        time.sleep(0.5)
                        sql_query = '''SELECT image_id FROM oge_image WHERE image_identification = %s'''
                        cursor.execute(sql_query, (image_identification,))
                        result = cursor.fetchone()
                        if result:
                            image_id = result[0]
                        else:
                            raise RuntimeError(f"Failed to get image_id for image_identification: {image_identification}")
                    # 插入geom属性
                    # noinspection SqlResolve
                    sql_geom = '''update oge_image SET geom = ST_GeomFromText('POLYGON(('||%s||' '||%s||','||%s||' '||%s||',
                        '||%s||' '||%s||','||%s||' '||%s||','||%s||' '||%s||'))',4326) WHERE image_id = %s
                    '''
                    values_geom = [
                        upper_left_long, upper_left_lat, upper_right_long, upper_right_lat,
                        lower_right_long, lower_right_lat, lower_left_long, lower_left_lat,
                        upper_left_long, upper_left_lat, image_id
                    ]
                    cursor.execute(sql_geom, values_geom)
                    self.conn.commit()
                    if create_preview_or_thumb:
                        self.import_preview_or_thumb(metadata_dict['tif_file'], scale, image_id, 'preview')
                        self.import_preview_or_thumb(metadata_dict['tif_file'], scale * 4, image_id, 'thumb')
                    info_message = (f"image_id: {image_id}, image_identification: {image_identification} "
                                    f"Successfully inserted image metadata into database")
                    self.log_progress(f"{info_message}")
                return
            except psycopg.OperationalError as e:
                # 捕获连接异常，重新连接数据库
                self.log_warning(f"OperationalError: {str(e)}. Reconnecting to the database...")
                self.conn.connect()  # 重新连接数据库
                retries += 1
            except psycopg.errors.UniqueViolation as e:
                self.update_sequence = True
                self.conn.rollback()
                self.handle_error(f"UniqueViolation: {str(e)}", False)
                retries += 1
            except Exception as e:
                self.conn.rollback()
                error_message = f"Error during insertion: {e}"
                self.handle_error(error_message, False)
                retries += 1
        if retries >= self.max_retries:
            self.handle_error(f"Max retries reached. Failed to insert meta data")
        pass
