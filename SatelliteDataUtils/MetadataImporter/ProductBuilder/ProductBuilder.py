from SatelliteDataUtils.MetadataImporter.SQLConnector.BaseSQLConnector import BaseSQLConnector
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
import yaml
import json

class ProductBuilder(BaseLogger):
    def __init__(self, product_yaml, log_filename='product_info.log', enable_logging=True, log_level=logging.INFO,
                 db_host=None, db_port=None, db_user=None, db_password=None, db_name=None):
        self.db_host = db_host
        self.db_port = db_port
        self.db_user = db_user
        self.db_password = db_password
        self.db_name = db_name
        self.product_yaml = product_yaml
        self.max_retries = 3
        self.update_sequence = False
        super(BaseMetadataImporter, self).__init__(log_filename, enable_logging, log_level)
        self.conn = BaseSQLConnector(db_host, db_user, db_password, db_name, db_port,
                                     log_filename=log_filename, enable_logging=enable_logging, log_level=log_level)
    @staticmethod
    def load_config(file_path="config.yml", encoding="utf-8"):
        with open(file_path, 'r', encoding=encoding) as config_file:
            return yaml.safe_load(config_file)

    def create_product(self):
        product_config = self.load_config(self.product_yaml)
        oge_data_resource_product = product_config['oge_data_resource_product']
        sensor = oge_data_resource_product['sensor']
        sensor_key = None
        sensor_name = sensor['sensor_name']
        platform_name = sensor['platform_name']
        sensor_sql = f"SELECT * FROM oge_sensor WHERE sensor_name = '{sensor_name}' AND platform_name = '{platform_name}'"
        # 检查传感器是否存在
        with self.conn.cursor() as cursor:
            cursor.execute(sensor_sql, (sensor_name, platform_name))
            sensor_result = cursor.fetchone()
            if sensor_result is None:
                sensor_insert_sql = f"INSERT INTO oge_sensor (sensor_name, platform_name) VALUES ('{sensor_name}', '{platform_name}')"
                cursor.execute(sensor_insert_sql)
                self.conn.commit()
                cursor.execute(sensor_sql)
                if cursor.rowcount > 0:
                    self.logprocess(f"Inserted sensor {sensor_name} for platform {platform_name}")
                    check_sensor_key_sql = f"SELECT sensor_key FROM oge_sensor WHERE sensor_name = '{sensor_name}' AND platform_name = '{platform_name}'"
                    cursor.execute(check_sensor_key_sql)
                    sensor_key = cursor.fetchone()[0]
                else:
                    self.log_error(f"Failed to insert sensor {sensor_name} for platform {platform_name}")
            else: # 如果传感器已经存在
                sensor_key = sensor_result[0]
        name = oge_data_resource_product['name']
        product_type = oge_data_resource_product['product_type']
        dtype = oge_data_resource_product['dtype']
        owner = oge_data_resource_product['owner']
        register_time = oge_data_resource_product['register_time']
        if register_time is None:
            register_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        update_by = oge_data_resource_product['update_by']
        update_time = oge_data_resource_product['update_time']
        if update_time is None:
            update_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        label = oge_data_resource_product['label']
        label_id = oge_data_resource_product['label_id']
        description = oge_data_resource_product['description']
        db_id = oge_data_resource_product['db_id']
        subject = oge_data_resource_product['subject']
        alias = oge_data_resource_product['alias']
        land_cover_adapt = oge_data_resource_product['land_cover_adapt']
        data_size = oge_data_resource_product['data_size']
        image_amount = oge_data_resource_product['image_amount']
        start_time = oge_data_resource_product['start_time']
        end_time = oge_data_resource_product['end_time']
        cover_area = oge_data_resource_product['cover_area']
        resolution = oge_data_resource_product['resolution']
        status = oge_data_resource_product['status']
        sample_code = oge_data_resource_product['sample_code']
        is_publish = oge_data_resource_product['is_publish']
        description_en = oge_data_resource_product['description_en']
        alias_en = oge_data_resource_product['alias_en']
        image_amount_en = oge_data_resource_product['image_amount_en']
        cover_area_en = oge_data_resource_product['cover_area_en']
        source_type = oge_data_resource_product['source_type']
        product_insert_sql = ('INSERT INTO oge_data_resource_product (sensor_key, name, product_type, dtype, owner, register_time, update_by, update_time, label, label_id, description, db_id, subject, alias, land_cover_adapt, data_size, image_amount, start_time, end_time, cover_area, resolution, status, sample_code, is_publish, description_en, alias_en, image_amount_en, cover_area_en, source_type) '
                              'VALUES (' + '%s,' * 27 + '%s)')
        with self.conn.cursor() as cursor:
            cursor.execute(product_insert_sql, (sensor_key, name, product_type, dtype, owner, register_time, update_by, update_time, label, label_id, description, db_id, subject, alias, land_cover_adapt, data_size, image_amount, start_time, end_time, cover_area, resolution, status, sample_code, is_publish, description_en, alias_en, image_amount_en, cover_area_en, source_type))
            self.conn.commit()
            if cursor.rowcount > 0:
                self.log_progress(f"Inserted product {name}")
            else:
                self.handle_error(f"Failed to insert product {name}")
                return None
        # 检查波段
        oge_measurement = product_config['oge_measurement']
        oge_product_measurement = product_config['oge_product_measurement']
        for measurement in oge_measurement:
            measurement_key = measurement['measurement_key']
            measurement_name = measurement['measurement_name']
            measurement_sql = f"SELECT * FROM oge_measurement WHERE measurement_name = '{measurement_name}'"
            with self.conn.cursor() as cursor:
                cursor.execute(measurement_sql)
                measurement_result = cursor.fetchone()
                if measurement_result is None:
                    create_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    polarisation = measurement['polarisation']
                    measurement_insert_sql = (f"INSERT INTO oge_measurement (measurement_name, polarisation, create_time, create_by) "
                                              f"VALUES (%s, %s, %s, %s)")
                    cursor.execute(measurement_insert_sql, (measurement_name, polarisation, create_time, 'admin'))
                    self.conn.commit()
                    cursor.execute(measurement_sql)
                    measurement_query_result = cursor.fetchone()
                    if measurement_query_result is not None:
                        for item in oge_product_measurement:
                            if item['measurement_key'] == measurement_key:
                                item['measurement_key'] = measurement_query_result[0]
                                break
                        measurement['measurement_key'] = measurement_query_result[0] # 更新连接表信息
                        self.log_progress(f"Inserted measurement {measurement_name}")
                    else:
                        self.handle_error(f"Failed to insert measurement {measurement_name}")
                        return None
        # 插入产品与波段关联记录
        for product_measurement in oge_product_measurement:
            product_key = product_measurement['product_key']
            measurement_key = product_measurement['measurement_key']
            band_num = product_measurement['band_num']
            resolution = product_measurement['resolution']
            create_by = 'admin'
            create_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            unit = product_measurement['unit']
            band_rank = product_measurement['band_rank']
            resolution_m = product_measurement['resolution_m']
            band_train = product_measurement['band_train']
            INSERT_PRODUCT_MEASUREMENT_SQL = ('INSERT INTO oge_product_measurement (product_key, measurement_key, band_num, resolution, create_by, create_time, unit, band_rank, resolution_m, band_train) '
                                              'VALUES (' + '%s,' * 9 + '%s)')
            with self.conn.cursor() as cursor:
                cursor.execute(INSERT_PRODUCT_MEASUREMENT_SQL, (product_key, measurement_key, band_num, resolution, create_by, create_time, unit, band_rank, resolution_m, band_train))
                self.conn.commit()
                if cursor.rowcount > 0:
                    self.log_progress(f"Inserted product measurement for product {product_key}")
                else:
                    self.handle_error(f"Failed to insert product measurement for product {product_key}")
                    return None
