import os
import concurrent.futures
from SatelliteDataUtils.Converter.CustomConverter import CustomConverter
from SatelliteDataUtils.MetadataImporter.CustomMetadataImporter import CustomMetadataImporter
from SatelliteDataUtils.RasterDataImporter.CustomRasterDataImporter import CustomRasterDataImporter
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_remove_file, safe_rename_file
import logging
from SatelliteDataUtils.BaseDataPipeline import BaseDataPipeline
from osgeo import gdal
import re
import platform
import time

class CustomDataPipeline(BaseDataPipeline):
    def __init__(self,
                 pipeline_id,
                 # 日志参数
                 log_filename='custom.log', enable_logging=True, log_level=logging.INFO,
                 # 切片参数
                 convert_input_data='/mnt/storage/oge/origin', convert_output_data='/mnt/storage/oge/origin/DOM_COG',
                 tile_size=256, convert_max_worker=16,
                 # 元数据上传参数(postgresql)
                 metadata_input='',
                 db_host='YOUR_DB_HOST', db_port=3306, db_user='YOUR_DB_USER', db_password='YOUR_DB_PASSWORD', db_name='YOUR_DB_NAME',
                 # 上传对象存储服务器参数
                 server_type='bos',
                 server_host='bj.bcebos.com', access_key_id='YOUR_ACCESS_KEY_ID',
                 secret_access_key='YOUR_SECRET_ACCESS_KEY', upload_max_worker=16,
                 s3_path='',
                 # 附加参数
                 clear_cog_temp_files=False, product_key=None, scene_multi_file=False
                 ):
        super(CustomDataPipeline, self).__init__(pipeline_id=pipeline_id, log_filename=log_filename, enable_logging=enable_logging,
                                                 log_level=log_level)
        self.converter = CustomConverter(input_data=convert_input_data, output_data=convert_output_data,
                                         tile_size=tile_size,
                                         max_workers=convert_max_worker, log_filename=log_filename,
                                         enable_logging=enable_logging, log_level=log_level)
        self.metadata_importer = CustomMetadataImporter(metadata_input=metadata_input, product_key=product_key,
                                                        db_host=db_host, db_port=db_port, db_name=db_name,
                                                        db_user=db_user, db_password=db_password,
                                                        log_filename=log_filename, enable_logging=enable_logging,
                                                        log_level=log_level)
        self.raster_data_importer = CustomRasterDataImporter(server_type=server_type,
                                                             server_host=server_host, access_key_id=access_key_id,
                                                             secret_access_key=secret_access_key,
                                                             max_workers=upload_max_worker, log_filename=log_filename,
                                                             enable_logging=enable_logging, log_level=log_level,
                                                             s3_path=s3_path)
        self.clear_cog_temp_files = clear_cog_temp_files
        # 一景有多个文件
        self.scene_multi_file = scene_multi_file

    def data_pipeline(self, **kwargs):
        if self.scene_multi_file:
            super().data_pipeline('Custom')
        else:
            self.status_info['status'] = 'running'
            input_path_list, output_path_list = self.converter.set_cog_path_list()
            self.log_progress(f'Total input path list num: {len(input_path_list)}')
            self.status_info['download_task']['total'] = len(input_path_list)
            self.status_info['download_task']['success'] = len(input_path_list)
            self.status_info['imported_scene']['total'] = len(input_path_list)
            self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            convert_futures = []
            upload_futures = []
            # 切片进程池
            process_pool = concurrent.futures.ProcessPoolExecutor(max_workers=self.converter.max_workers)
            # 上传线程池
            upload_pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.raster_data_importer.max_workers)
            scene_dict = {}
            for input_path, output_path in zip(input_path_list, output_path_list):
                dataset = gdal.Open(input_path, gdal.GA_ReadOnly)
                band_count = dataset.RasterCount

                # 获取不带扩展名的文件基本名称
                base_filename = os.path.basename(input_path)
                scene_key, ext = os.path.splitext(base_filename)

                # 创建场景字典
                scene_dict[scene_key] = {
                    'band_count': band_count,
                    'uploaded': [],
                    "status": 0,
                    'origin_tif': input_path,
                    'band_file_path': []
                }

                self.status_info['convert_task']['total'] += band_count
                self.status_info['upload_task']['total'] += band_count
                self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

                if band_count > 1:
                    res = self.converter.split_multiband_tiff(input_path, os.path.dirname(input_path))
                    if res is None:
                        self.handle_error(f"Error in split_multiband_tiff: {input_path}", False)
                        continue
                    for band in range(1, band_count + 1):
                        # 为分离的波段创建文件名
                        band_filename = f"{scene_key}_B{band}.tif"
                        band_input_path = os.path.join(os.path.dirname(input_path), band_filename)
                        scene_dict[scene_key]['band_file_path'].append(band_input_path)
                        band_output_path = os.path.join(os.path.dirname(output_path), band_filename)
                        new_task = (self.converter.convert_to_cog, band_input_path, band_output_path,
                                    self.converter.tile_size, self.log_filename, self.log_level)
                        convert_futures.append(process_pool.submit(*new_task))
                else:
                    new_task = self.converter.convert_to_cog, input_path, output_path, self.converter.tile_size
                    convert_futures.append(process_pool.submit(*new_task))

            self.log_progress('Start converting and uploading tasks.')

            while True:
                if len(convert_futures) + len(upload_futures) == 0:
                    break

                for future in convert_futures.copy():
                    if future.done():
                        convert_output = future.result()
                        convert_futures.remove(future)
                        if convert_output is None:
                            continue
                        self.log_progress(f'Convert successfully: {convert_output}')
                        self.status_info['convert_task']['success'] += 1
                        self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                        object_key = convert_output.replace(self.converter.convert_output_data, '')
                        if platform.system() == 'Windows':
                            object_key = object_key.replace('\\', '/')
                        new_task = self.raster_data_importer.upload_object, 'ogebos', object_key, convert_output
                        upload_futures.append(upload_pool.submit(*new_task))
                        break

                for future in upload_futures.copy():
                    if future.done():
                        upload_output = future.result()
                        upload_futures.remove(future)
                        if upload_output is None:
                            continue
                        self.log_progress(f'Upload successfully: {upload_output}')
                        self.status_info['upload_task']['success'] += 1
                        self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

                        # 获取上传文件的基本名称
                        upload_basename = os.path.basename(upload_output)

                        # 尝试识别场景名和波段名
                        scene_name = None
                        is_band_file = False

                        # 检查是否是带波段标识的文件名（如 XXX_B1.tif）
                        pattern = r"^(.*)_(B\d+)\.tif$"
                        match = re.match(pattern, upload_basename, re.IGNORECASE)

                        if match:
                            # 如果匹配成功，提取场景名和波段名
                            scene_name = match.group(1)
                            is_band_file = True
                        else:
                            # 如果不匹配该模式，尝试获取不带扩展名的文件名作为场景名
                            scene_name, ext = os.path.splitext(upload_basename)

                            # 检查是否本身就含有波段标识，如 LC08_L2SP_123038_20230116_20230131_02_T1_SR_B1
                            if re.search(r'_B\d+$', scene_name, re.IGNORECASE):
                                is_band_file = True

                        # 确保场景名在字典中
                        if scene_name not in scene_dict:
                            # 如果找不到确切匹配，尝试找到最相近的键
                            matching_keys = [key for key in scene_dict.keys() if key in scene_name or scene_name in key]
                            if matching_keys:
                                scene_name = matching_keys[0]  # 使用第一个匹配的键
                            else:
                                self.handle_error(f"Cannot find matching scene for {upload_basename}", False)
                                continue

                        # 记录上传成功的文件
                        scene_dict[scene_name]['uploaded'].append(upload_basename)
                        current_scene_dict = scene_dict[scene_name]

                        # 检查是否所有波段都已上传
                        if (len(current_scene_dict['uploaded']) == current_scene_dict['band_count']
                                and current_scene_dict['status'] == 0):
                            s3_path = upload_output.replace(self.converter.convert_output_data, '')
                            s3_path = os.path.dirname(s3_path)
                            if s3_path.startswith("/"):
                                s3_path = s3_path.lstrip("/")
                            s3_path = os.path.join('/'+self.raster_data_importer.s3_path, s3_path)
                            s3_path = s3_path.lstrip("/")
                            if platform.system() == 'Windows':
                                s3_path = s3_path.replace('\\', '/')

                            # 确定导入元数据的TIF路径
                            if is_band_file and current_scene_dict['band_count'] > 1:
                                # 使用第一个波段文件，如果是多波段场景
                                tif_path = os.path.join(os.path.dirname(upload_output), f"{scene_name}_B1.tif")
                                # 确认文件存在，否则使用当前上传文件
                                if not os.path.exists(tif_path):
                                    tif_path = upload_output
                            else:
                                # 使用当前上传文件
                                tif_path = upload_output

                            # new_scene_name = scene_name.rsplit(".", 1)[0]
                            new_scene_name = scene_name
                            self.metadata_importer.import_metadata(tif_path=tif_path,
                                                                   s3_path=s3_path,
                                                                   image_identification=new_scene_name)
                            current_scene_dict['status'] = 1
                            self.status_info['imported_scene']['success'] += 1
                            self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

                            # 清理临时文件
                            if self.clear_cog_temp_files:
                                if current_scene_dict['band_count'] > 1:
                                    for band in range(1, current_scene_dict['band_count'] + 1):
                                        del_file = os.path.join(os.path.dirname(upload_output),
                                                                f"{scene_name}_B{band}.tif")
                                        safe_remove_file(del_file)
                                for band_file in scene_dict[scene_name]['band_file_path']:
                                    safe_remove_file(band_file)

            self.status_info['status'] = 'finished'
            self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            self.log_progress('All tasks have been completed.')


if __name__ == "__main__":

    pipeline = CustomDataPipeline(pipeline_id='1',
                                  convert_input_data=r'D:\temp\in',
                                  convert_output_data=r'D:\temp\out',
                                  tile_size=256, convert_max_worker=1,
                                  db_host='YOUR_DB_HOST',
                                  db_name='YOUR_DB_NAME',
                                  db_user='YOUR_DB_USER',
                                  db_password='YOUR_DB_PASSWORD',
                                  db_port=30865,
                                  server_type='minio',
                                  server_host='172.20.70.143:9006',
                                  access_key_id='YOUR_ACCESS_KEY_ID',
                                  secret_access_key='YOUR_SECRET_ACCESS_KEY',
                                  upload_max_worker=1,
                                  s3_path='Test',
                                  clear_cog_temp_files=True,
                                  product_key=387,
                                  scene_multi_file=False,
                                  log_filename='D:/customPipeline.log')
    pipeline.data_pipeline()
