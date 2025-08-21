import logging
import shutil
import time
from abc import ABC, abstractmethod
from typing import Type
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
import concurrent.futures
from concurrent.futures import wait, ALL_COMPLETED, FIRST_COMPLETED
import os
import re
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_make_dir
import queue
import requests
from threading import Thread

class BaseDataPipeline(BaseLogger, ABC):
    def __init__(self, pipeline_id=None, clear_origin_temp_files=False, clear_cog_temp_files=False,
                 is_update_product_info=True, base_downloaded_scene=False, base_downloaded_path='.',
                 log_filename='datapipeline.log', enable_logging=True, log_level=logging.INFO):
        self.status_info = {
            'status': 'initial',
            'status_code': 0,
            'progress': 0,
            'download_task': {'total': 0, 'success': 0},
            'convert_task': {'total': 0, 'success': 0},
            'upload_task': {'total': 0, 'success': 0},
            'imported_scene': {'total': 0, 'success': 0},
            'update_time': time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        }
        if pipeline_id is not None:
            self.status_info['pipeline_id'] = pipeline_id
        self.base_downloaded_scene = base_downloaded_scene
        self.base_downloaded_path = base_downloaded_path
        self.stop_tag = False
        self.downloader = None
        self.converter = None
        self.metadata_importer = None
        self.raster_data_importer = None
        self.band_count = {'Landsat': 11,
                           'Sentinel': 13,
                           'Modis': {
                               'MYD09A1': 13,
                               'MOD09A1': 13,
                               'MYD09Q1': 4,
                               'MOD09Q1': 4,
                               'MOD13Q1': 2,
                               'MOD13A1': 12,
                               'MYD13A1': 12,
                           },
                           'GF': {
                               'GF6': 13
                           }
                           }
        self.check_band_dict = {
            'Landsat': ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'B9', 'B10', 'B11'],
            'Sentinel': ['B01', 'B02', 'B03', 'B04', 'B05', 'B06', 'B07', 'B08', 'B8A', 'B09', 'B10', 'B11', 'B12'],
            'Modis': {
                'MYD09A1': ['sur_refl_b01', 'sur_refl_b02', 'sur_refl_b03', 'sur_refl_b04', 'sur_refl_b05',
                            'sur_refl_b06',
                            'sur_refl_b07', 'sur_refl_day_of_year', 'sur_refl_qc_500m', 'sur_refl_raz',
                            'sur_refl_state_500m', 'sur_refl_szen', 'sur_refl_vzen'],
                'MOD09A1': ['sur_refl_b01', 'sur_refl_b02', 'sur_refl_b03', 'sur_refl_b04', 'sur_refl_b05',
                            'sur_refl_b06',
                            'sur_refl_b07', 'sur_refl_day_of_year', 'sur_refl_qc_500m', 'sur_refl_raz',
                            'sur_refl_state_500m', 'sur_refl_szen', 'sur_refl_vzen'],
                'MOD09Q1': ['sur_refl_b01', 'sur_refl_b02', 'sur_refl_state_250m', 'sur_refl_qc_250m'],
                'MYD09Q1': ['sur_refl_b01', 'sur_refl_b02', 'sur_refl_state_250m', 'sur_refl_qc_250m'],
                'MOD13A1': ['NDVI', 'EVI', 'VIQuality', 'Red', 'NIR', 'Blue', 'MIR',
                            'ViewZenith', 'SunZenith', 'RelativeAzimuth', 'DayOfYear',
                            'pixelReliability'],
                'MYD13A1': ['NDVI', 'EVI', 'VIQuality', 'Red', 'NIR', 'Blue', 'MIR',
                            'ViewZenith', 'SunZenith', 'RelativeAzimuth', 'DayOfYear',
                            'pixelReliability'],
                'MOD13Q1': ['NDVI', 'EVI']
            },
            'GF': {
                'GF6': ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'VAA', 'VZA', 'SAA', 'SZA', 'QA']
            }
        }
        self.default_bucket = 'ogebos'
        self.uploaded_queue = queue.Queue()
        self.clear_origin_temp_files = clear_origin_temp_files
        self.clear_cog_temp_files = clear_cog_temp_files
        self.default_band = None
        self.is_update_product_info = is_update_product_info
        super(BaseDataPipeline, self).__init__(log_filename, enable_logging, log_level)
        check_status = Thread(target=self.update_status)
        check_status.start()

    @staticmethod
    def add_and_convert_units(size_1, unit_1, size_2, unit_2):
        def convert_to_MB(byte_size, unit_str):
            # 将TB、GB字节数转换为MB
            units_arr = ['MB', 'GB', 'TB']
            index = units_arr.index(unit_str)
            for _ in range(0, index):
                byte_size *= 1024.0
            return byte_size

        if unit_1 not in ['MB', 'GB', 'TB'] or unit_2 not in ['MB', 'GB', 'TB']:
            raise ValueError("Unit must be one of 'MB', 'GB', 'TB'.")
        # 将两个文件大小转换为MB，相加，并再次转换为合适的单位
        size1_MB = convert_to_MB(size_1, unit_1)
        size2_MB = convert_to_MB(size_2, unit_2)
        # print(f"size1_MB: {size1_MB}, size2_MB: {size2_MB}")
        result_size = size1_MB + size2_MB
        # 转换为合适的单位
        units = ['MB', 'GB', 'TB']
        unit = None
        for i in units:
            unit = i
            if result_size < 1024.0:
                break
            result_size /= 1024.0
        return result_size, unit

    def get_status(self):
        status_info = self.status_info.copy()
        if status_info['status'] == 'running':
            status_info['status_code'] = 1
        elif status_info['status'] == 'finished':
            status_info['status_code'] = 2
        else:
            status_info['status_code'] = 0
        # success = status_info['imported_scene']['success']
        # total = status_info['imported_scene']['total']
        success = status_info['convert_task']['success'] + status_info['upload_task']['success']
        total = status_info['convert_task']['total'] + status_info['upload_task']['total']
        if total == 0:
            status_info['progress'] = 100
        else:
            status_info['progress'] = (success / total * 100)
        return status_info

    def update_status(self):
        preview_status_info = None
        while True:
            if self.stop_tag:
                break
            status_info = self.status_info.copy()
            if preview_status_info == status_info:
                time.sleep(5)
                continue
            else:
                preview_status_info = status_info.copy()
            if status_info['status'] == 'running':
                status_info['status_code'] = 1
            elif status_info['status'] == 'finished':
                status_info['status_code'] = 2
            elif status_info['status'] == 'stopped':
                status_info['status_code'] = 0
                break
            else:
                status_info['status_code'] = 0
            success = status_info['convert_task']['success'] + status_info['upload_task']['success']
            total = status_info['convert_task']['total'] + status_info['upload_task']['total']
            status_info['progress'] = (success / total * 100)
            data = {
                "id": status_info['pipeline_id'],
                "progress": status_info['progress'],
                "status": status_info['status_code']
            }
            print(data)
            # res = requests.post('http://124.220.64.41:6007/oge-user-boot/localize/updateTask', json=data, timeout=5)
            # if res.status_code != 200:
            #     self.handle_error(f"Update status failed.", False)
            if status_info['status'] == 'finished':
                break
            time.sleep(5)

    def stop_pipeline(self):
        self.stop_tag = True
        self.status_info['status'] = 'stopping'

    # noinspection SqlDialectInspection
    def update_product_info(self, product_name, upload_count, product_dict):
        # 获取产品信息
        product_count = 0
        with self.metadata_importer.conn.cursor() as cursor:
            # 查询产品信息
            # noinspection SqlResolve
            sql_query = f"SELECT data_size, image_amount FROM oge_data_resource_product WHERE name = %s"
            cursor.execute(sql_query, (product_name,))
            result = cursor.fetchone()

            if result is not None:
                product_size_str = result[0]
                # 使用正则表达式匹配数字
                product_matches = re.search(r'(\d+)', result[1])
                # 如果匹配成功，获取匹配到的数字部分
                if product_matches:
                    product_count = int(product_matches.group(1))
            else:
                self.handle_error(f"Error: No product founded for {product_name}", False)
                return False
            # 正则匹配结果
            pattern = re.compile(r'(\d+(\.\d*)?)([A-Za-z]+)')
            match = pattern.search(product_size_str)
            if match:
                self.log_progress(f"Match {product_name} size: {product_size_str}, Start update...")
                product_number = float(match.group(1))
                product_unit = str(match.group(3))
                # 计算更新后的总数据大小
                product_dict['size'], product_dict['unit'] = self.add_and_convert_units(product_dict['size'],
                                                                                        product_dict['unit'],
                                                                                        product_number,
                                                                                        product_unit)

                # 执行更新操作
                new_size_str = f"{product_dict['size']:.1f}{product_dict['unit']}"
                if new_size_str == product_size_str:  # 更新数据量过小，跳过更新data_size
                    self.log_progress(f"{product_name} size is not changed, skip update.")
                    if upload_count > 0:  # 更新景数不为0
                        # 更新产品数量
                        # noinspection SqlResolve
                        update_query = f"UPDATE oge_data_resource_product SET image_amount = %s WHERE name = %s"
                        product_count += upload_count
                        product_count_str = f"{product_count}景"
                        cursor.execute(update_query, (product_count_str, product_name))
                        # 提交事务
                        self.metadata_importer.conn.commit()
                        self.log_progress(f"Update {product_name} image_amount to {product_count} success.")
                else:  # data_size发生了变化
                    # 更新产品大小和数量
                    # noinspection SqlResolve
                    update_query = (f"UPDATE oge_data_resource_product SET data_size = %s, image_amount = %s "
                                    f"WHERE name = %s")
                    product_count += upload_count
                    product_count_str = f"{product_count}景"
                    cursor.execute(update_query, (new_size_str, product_count_str, product_name))
                    # 提交事务
                    self.metadata_importer.conn.commit()
                    self.log_progress(
                        f"Update {product_name} size to {new_size_str}, image_amount to {product_count} success.")
                return True

    def grep_metadata_file(self, input_dir, data_type):
        metadata_file_path = None
        if data_type == 'Landsat':  # txt文件类型
            txt_files = get_file_or_dir(input_dir, 'all_files', ['.txt', '.TXT'])
            metadata_file_path = None
            if txt_files:
                for txt_file in txt_files:
                    # 获取文件名和扩展名
                    file_name, file_extension = os.path.splitext(os.path.basename(txt_file))
                    if file_name.endswith('_MTL'):
                        metadata_file_path = txt_file
        elif data_type == 'Sentinel':  # 默认使用XML
            xml_file_path = get_file_or_dir(input_dir, 'all_files', ['.xml', '.XML'])
            for xml_file in xml_file_path:
                if os.path.basename(xml_file) == 'MTD_TL.xml':
                    metadata_file_path = xml_file
        elif data_type == 'Modis':
            xml_file_path = get_file_or_dir(input_dir, 'all_files', ['.xml', '.XML'])
            for xml_file in xml_file_path:
                if os.path.basename(xml_file) == os.path.basename(input_dir) + '.hdf.xml':
                    metadata_file_path = xml_file
        elif data_type == 'GF':
            xml_file_path = get_file_or_dir(input_dir, 'all_files', ['.xml', '.XML'])
            for xml_file in xml_file_path:
                if not xml_file.endswith('rpb.aux.xml') and xml_file != 'order.xml':
                    metadata_file_path = xml_file
        if metadata_file_path is not None:
            self.log_progress(f'Found metadata file: {metadata_file_path}')
            return metadata_file_path
        else:
            self.handle_error(f'Not found metadata file: {input_dir}, abort', False)
            return None

    def grep_file_prefix(self, dirname, data_type):
        if data_type == 'Landsat':
            file_prefix = dirname + r'_B[^\s]+\.(TIF|tif)$'
        elif data_type == 'Sentinel':
            pattern = re.compile(r'^\w{3}_\w{6}_(\d{8}T\d{6})_\w{5}_\w{4}_(\w{6})_\d{8}T\d{6}')
            match = pattern.search(dirname)
            file_prefix = match.group(2) + '_' + match.group(1) + r'_B[^\s]+\.(JP2|jp2)$'
        elif data_type == 'Modis':
            file_prefix = dirname + r'\.(HDF|hdf)$'
        elif data_type == 'GF':
            file_prefix = dirname + r'_[^\s]+\.(TIF|tif)$'
        else:
            self.handle_error(f'Unknown data type {data_type}, abort', False)
            return None
        return file_prefix

    def grep_path_info(self, scene, data_type):
        if data_type == 'Landsat':
            product_pattern = re.compile(r'^(\w{4}_\w{4})_(\d{3})(\d{3})_\d{8}_\d{8}_(\d{2}_\w{2})')
            product_match = product_pattern.search(scene)
            row = product_match.group(2)
            col = product_match.group(3)
            product_name = product_match.group(1) + '_C' + product_match.group(4)
            path_info = {'row': row, 'col': col, 'product_name': product_name}
        elif data_type == 'Sentinel':
            product_pattern = re.compile(r'^(\w{3}_\w{6})_\d{8}T\d{6}_\w{5}_\w{4}_\w{6}_\d{8}T\d{6}')
            product_match = product_pattern.search(scene)
            product_name = product_match.group(1)
            path_info = {'product_name': product_name}
        elif data_type == 'Modis':
            product_pattern = re.compile(r'^(\w{7})\.\w(\d{4})(\d{3})\.\w+\.\w+\.\d{13}')
            product_match = product_pattern.search(scene)
            product_name = product_match.group(1)
            year = product_match.group(2)
            day = product_match.group(3)
            path_info = {'product_name': product_name, 'year': year, 'day': day}
        elif data_type == 'GF':
            product_pattern = re.compile(r'^(\w{3})_\w{3}_\w\d+(\.\d+)?_\w\d+(\.\d+)?_\d{8}_\w{3}\d{10}')
            product_match = product_pattern.search(scene)
            product_name = product_match.group(1)
            path_info = {'product_name': product_name}
        elif data_type == 'Custom':
            pass
        else:
            self.handle_error(f'Unknown data type {data_type}, abort', False)
            return None
        return path_info

    def grep_metadata_scene_path(self, dirname):
        return os.path.join(self.converter.convert_output_data, dirname)

    @abstractmethod
    def data_pipeline(self, data_type):
        self.status_info['status'] = 'running'
        product_info_dict = {}
        enable_downloader = self.downloader is not None
        destinations = self.downloader.download_path if enable_downloader else self.base_downloaded_path
        download_futures = []
        convert_futures = []
        upload_futures = []
        repository_dict = {}
        # 下载线程池
        download_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=self.downloader.max_workers if enable_downloader else 1)
        # 切片进程池
        process_pool = concurrent.futures.ProcessPoolExecutor(max_workers=self.converter.max_workers)
        # 上传线程池
        upload_pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.raster_data_importer.max_workers)
        if self.base_downloaded_scene and self.base_downloaded_path is not None:
            download_scene = get_file_or_dir(self.base_downloaded_path, 'dirs')
        else:
            download_scene = self.downloader.scenes_download
        # 更新下载任务总数状态
        self.status_info['download_task']['total'] = len(download_scene)
        if data_type != 'Modis':
            self.status_info['imported_scene']['total'] = len(download_scene)
        else:
            self.status_info['imported_scene']['total'] = len(download_scene) // 2
        self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

        if self.base_downloaded_scene and self.base_downloaded_path is not None:
            # 从本地文件夹中获取已下载的场景
            def fetch_downloaded_scene(path):
                return os.path.dirname(path), os.path.basename(path)

            for scene_path in download_scene:
                new_task = fetch_downloaded_scene, scene_path
                download_futures.append(download_pool.submit(*new_task))
        else:
            # 在线程池中执行下载任务
            for index, url in enumerate(self.downloader.scenes_download):
                new_task = self.downloader.download_data_stream, url, destinations, None, index, True, 5
                download_futures.append(download_pool.submit(*new_task))
        # 检查文件上传完整性
        timeout = 300
        retries = 0
        while True:
            try:
                if self.stop_tag:
                    break
                if len(download_futures) + len(convert_futures) + len(upload_futures) == 0:
                    break
                all_futures = download_futures + convert_futures + upload_futures
                all_unfinished = [future for future in all_futures if not future.done()]
                if len(all_unfinished) != 0:
                    wait(all_unfinished, timeout=timeout, return_when=FIRST_COMPLETED)
                # 检查下载任务是否完成
                for future in download_futures.copy():
                    if self.stop_tag:
                        self.log_progress('Stop download_futures...')
                        break
                    if not future.done():
                        continue
                    self.status_info['download_task']['success'] += 1
                    dest, dirname = future.result()
                    download_futures.remove(future)
                    if dest is None or dirname is None:
                        continue
                    if dirname not in repository_dict:
                        repository_dict[dirname] = {'dest': dest, 'to_postgreSQL': 0, 'status': 0}
                    else:
                        if repository_dict[dirname]['status'] == 1:
                            continue
                    self.log_progress(f'Download and decompress successfully: {dirname}')
                    # 进入切片处理的流程准备
                    self.log_progress(f'Start converting {dirname} to COG format...')
                    # 获取文件入库的标识
                    file_prefix = self.grep_file_prefix(dirname, data_type)
                    if file_prefix is None:
                        continue
                    if file_prefix not in repository_dict[dirname]:
                        repository_dict[dirname]['file_prefix'] = file_prefix
                    # 获取元数据文件路径
                    metadata_file_path = self.grep_metadata_file(os.path.join(dest, dirname), data_type)
                    if metadata_file_path is None:
                        continue
                    if metadata_file_path not in repository_dict[dirname]:
                        repository_dict[dirname]['metadata_file_path'] = metadata_file_path
                    # 获取转换的文件输入输出路径
                    input_path_list = []
                    output_path_list = []
                    if data_type == 'Landsat':
                        file_extension = ['.TIF', '.tif']
                    elif data_type == 'Sentinel':
                        file_extension = ['.JP2', '.jp2']
                    elif data_type == 'Modis':
                        file_extension = ['.hdf', '.HDF']
                    elif data_type == 'Custom':
                        file_extension = ['.TIF', '.tif']
                    else:
                        self.handle_error(f'Unknown data type {data_type}, abort')
                        return False
                    scene_files = get_file_or_dir(os.path.join(dest, dirname), 'all_files', file_extension)
                    for file in scene_files:
                        filename_pattern = re.compile(file_prefix)
                        if filename_pattern.match(os.path.basename(file)):
                            if data_type == 'Modis' and (file.endswith('.hdf') or file.endswith('.HDF')):
                                input_tif_list = self.converter.hdf_to_geotiff(file, os.path.dirname(file))
                                if input_tif_list is None:
                                    self.handle_error(f"Cannot create band tif files: {os.path.dirname(file)}", False)
                                for input_tif in input_tif_list:
                                    file_name, _ = os.path.splitext(os.path.basename(input_tif))
                                    input_path_list.append(input_tif)
                                    output_path_list.append(
                                        os.path.join(self.converter.convert_output_data, dirname, file_name + '.tif'))
                            else:
                                file_name, _ = os.path.splitext(os.path.basename(file))
                                input_path_list.append(file)
                                output_path_list.append(
                                    os.path.join(self.converter.convert_output_data, dirname, file_name + '.tif'))
                    for out_path in output_path_list:
                        if not os.path.exists(os.path.dirname(out_path)):
                            safe_make_dir(os.path.dirname(out_path))
                    check_convert_band = []
                    if 'check_convert_band' not in repository_dict[dirname]:
                        repository_dict[dirname]['check_convert_band'] = check_convert_band
                    self.status_info['convert_task']['total'] += len(input_path_list)
                    self.status_info['upload_task']['total'] += len(output_path_list)
                    # 在进程池中执行转换任务，并传递下载任务的返回路径
                    for input_file, output_file in zip(input_path_list, output_path_list):
                        new_convert_task = self.converter.convert_to_cog, input_file, output_file, self.converter.tile_size, \
                            self.log_filename, self.log_level
                        convert_futures.append(process_pool.submit(*new_convert_task))
                    break
                self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                # 检查转换任务是否完成
                for future in convert_futures.copy():
                    if self.stop_tag:
                        self.log_progress('Stop convert_futures...')
                        break
                    if not future.done():
                        continue
                    self.status_info['convert_task']['success'] += 1
                    convert_output = future.result()
                    convert_futures.remove(future)
                    if convert_output is None:
                        continue
                    convert_output = convert_output.replace("\\", "/")
                    # 获取景名
                    scene = os.path.basename(os.path.dirname(convert_output))
                    if repository_dict[scene]['status'] == 1:
                        continue
                    self.log_progress(f'Convert successfully: {convert_output}')
                    path_info = self.grep_path_info(scene, data_type)
                    if path_info is None:
                        continue
                    product_name = path_info['product_name']
                    self.log_progress(f'Uploading {convert_output} to the BOS...')
                    if data_type == 'Landsat':
                        row = path_info['row']
                        col = path_info['col']
                        upload_task = self.raster_data_importer.upload_object, self.default_bucket, \
                            'Landsat/raw_scene/Landsat8/', row, col, scene, convert_output
                    elif data_type == 'Sentinel':
                        upload_scene_name = scene if scene.endswith('.SAFE') else scene + '.SAFE'
                        upload_task = self.raster_data_importer.upload_object, self.default_bucket, \
                            '/Sentinel/Sentinel2/', product_name, upload_scene_name, convert_output
                    elif data_type == 'Modis':
                        upload_task = self.raster_data_importer.upload_object, self.default_bucket, \
                            '/Modis/', scene, convert_output
                    elif data_type == 'Custom':
                        upload_task = self.raster_data_importer.upload_object, self.default_bucket, \
                            scene, convert_output
                    else:
                        self.handle_error(f'Unknown data type {data_type}, abort upload')
                        continue
                    upload_futures.append(upload_pool.submit(*upload_task))
                    break
                self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                # 检查上传任务是否完成
                for future in upload_futures.copy():
                    if self.stop_tag:
                        self.log_progress('Stop upload_futures...')
                        break
                    if not future.done():
                        continue
                    self.status_info['upload_task']['success'] += 1
                    uploaded_res = future.result()
                    upload_futures.remove(future)
                    # 上传出现错误
                    if uploaded_res is None:
                        continue
                    # 上传成功
                    else:
                        #  获取景名
                        scene = os.path.basename(os.path.dirname(uploaded_res))
                        if scene is None:
                            raise TypeError("Invalid scene name in upload future.")
                        path_info = self.grep_path_info(scene, data_type)
                        if path_info is None:
                            continue
                        product_name = path_info['product_name']
                        # 计算对应产品栅格文件大小，后续更新数据库产品信息
                        if product_name not in product_info_dict:
                            product_info_dict[product_name] = {'size': os.path.getsize(uploaded_res) / (1024 * 1024),
                                                               'unit': 'MB', 'success_count': 0}
                        else:
                            product_info_dict[product_name]['size'] += os.path.getsize(uploaded_res) / (1024 * 1024)
                        if data_type == 'Landsat' or data_type == 'Sentinel':
                            band_pattern = re.compile(r'_(B\w+)\.(TIF|tif)$')
                        else:
                            band_pattern = re.compile(
                                r'^\w{7}\.\w\d{7}\.\w+\.\w+\.\d{13}_(\w+)\.(TIF|tif)$')
                        #  获取波段名
                        matches = band_pattern.search(os.path.basename(uploaded_res))
                        if matches is not None and matches.group(1) not in repository_dict[scene]['check_convert_band']:
                            repository_dict[scene]['check_convert_band'].append(matches.group(1))
                        self.uploaded_queue.put(uploaded_res)  # 将已上传的文件路径加入队列
                        self.log_progress(f'Upload BOS successfully: {uploaded_res}')
                        # 检查是否需要入库
                        if repository_dict[scene]['to_postgreSQL'] == 1:
                            metadata_create_flag = True
                        else:
                            metadata_create_flag = False
                        # metadata_create_flag False 标识还未入库
                        if not metadata_create_flag:
                            if data_type != 'Modis':
                                if all(band in repository_dict[scene]['check_convert_band'] for band in
                                       self.check_band_dict[data_type]):
                                    metadata_create_flag = True
                            else:  # Modis类型 按照产品处理
                                if product_name not in self.check_band_dict[data_type].keys():
                                    metadata_create_flag = True
                                else:
                                    if all(band in repository_dict[scene]['check_convert_band']
                                           for band in self.check_band_dict[data_type][product_name]):
                                        metadata_create_flag = True
                        # 尝试元数据入库
                        if metadata_create_flag:
                            try:
                                self.metadata_importer.import_metadata(repository_dict[scene]['metadata_file_path'],
                                                                       self.grep_metadata_scene_path(scene),
                                                                       default_band=self.default_band)
                                self.log_progress(f'Import metadata successfully: {scene}')
                                # 标记此景入库成功
                                repository_dict[scene]['to_postgreSQL'] = 1
                                self.status_info['imported_scene']['success'] += 1
                                self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

                            except Exception as e:
                                self.handle_error(f"Error in import_metadata: {str(e)}", False)
                        # 已入库，status不为1，需要清理原始文件Tag为True，清理原始下载文件
                        if (repository_dict[scene]['to_postgreSQL'] == 1 and
                                repository_dict[scene]['status'] != 1 and self.clear_origin_temp_files):
                            dest = repository_dict[scene]['dest']
                            dirname = scene
                            self.log_progress(f"Clearing download temporary files: {os.path.join(dest, dirname)}")
                            if os.path.exists(os.path.join(dest, dirname)) and os.path.isdir(
                                    os.path.join(dest, dirname)):
                                shutil.rmtree(os.path.join(dest, dirname))
                            if self.clear_origin_temp_files and not self.clear_cog_temp_files:
                                # 只清理原始文件, 不清理切片临时文件，标记为已完成
                                repository_dict[scene]['status'] = 1
                        # 已入库，status不为1，需要清理切片临时文件Tag为True，清理切片临时文件
                        if (repository_dict[scene]['to_postgreSQL'] == 1 and
                                repository_dict[scene]['status'] != 1 and self.clear_cog_temp_files):
                            dirname = scene
                            self.log_progress(f"Clearing cog temporary files: "
                                              f"{os.path.join(self.converter.convert_output_data, dirname)}")
                            if os.path.exists(os.path.join(self.converter.convert_output_data, dirname)) and \
                                    os.path.isdir(os.path.join(self.converter.convert_output_data, dirname)):
                                shutil.rmtree(os.path.join(self.converter.convert_output_data, dirname))
                            if not self.clear_origin_temp_files and self.clear_cog_temp_files:
                                # 只清理切片文件，不清理原始文件，标记为已完成
                                repository_dict[scene]['status'] = 1
                        # 已入库，status不为1，置为1标识已完成
                        if repository_dict[scene]['to_postgreSQL'] == 1 and repository_dict[scene]['status'] != 1:
                            repository_dict[scene]['status'] = 1
                self.status_info['update_time'] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            except concurrent.futures.TimeoutError:
                self.log_progress(f"Timeout, retrying...")
                retries += 1
                if retries > 5:
                    self.handle_error("Max retries exceeded, abort.")
                    break
            except Exception as e:
                self.handle_error(f"Error in data pipeline: {str(e)}", False)
                current_undone_download_size = len([future for future in download_futures if not future.done()])
                self.log_progress(f"current undone download future: {current_undone_download_size}")
                current_undone_convert_size = len([future for future in convert_futures if not future.done()])
                self.log_progress(f"current undone convert future: {current_undone_convert_size}")
                current_undone_upload_size = len([future for future in upload_futures if not future.done()])
                self.log_progress(f"current undone upload future: {current_undone_upload_size}")
                retries += 1
                if retries > 5:
                    self.handle_error("Max retries exceeded, abort.")
                    break
                self.log_progress(f"Retry {retries} times...")
        self.log_progress('Now close all pools...')
        if self.stop_tag:
            # 关闭线/进程池
            download_pool.shutdown(wait=False)
            process_pool.shutdown(wait=False)
            upload_pool.shutdown(wait=False)
        else:
            # 关闭线/进程池
            download_pool.shutdown(wait=True)
            process_pool.shutdown(wait=True)
            upload_pool.shutdown(wait=True)
        self.status_info['status'] = 'finished'
        if self.stop_tag:
            self.status_info['status'] = 'stopped'
            self.log_progress('Data pipeline stopped.')
            return False
        self.log_progress(f"Start check uploaded files...")
        # 检查队列中的所有元素
        results = []
        while not self.uploaded_queue.empty():  # 取出上传成功的所有文件存到列表
            result = self.uploaded_queue.get()
            results.append(result)
        for file in results:  # 遍历所有已上传文件，取出其产品，计算每个产品中每一景的上传成功文件数
            scene_name = os.path.basename(os.path.dirname(file))
            product_name = self.grep_path_info(scene_name, data_type)['product_name']
            if product_name not in product_info_dict.keys():
                product_info_dict[product_name] = {scene_name: {'success_count': 1}}
            else:
                if scene_name not in product_info_dict[product_name].keys():
                    product_info_dict[product_name][scene_name] = {'success_count': 1}
                else:
                    product_info_dict[product_name][scene_name]['success_count'] += 1
            # 更新景的波段信息
            if data_type == 'Landsat' or data_type == 'Sentinel':
                pattern = re.compile(r'_(B[^\s]+)\.(TIF|tif)$')
            else:
                pattern = re.compile(r'^\w{7}\.\w\d{7}\.\w+\.\w+\.\d{13}_(\w+)\.(TIF|tif)$')
            match = pattern.search(os.path.basename(file))
            band_name = match.group(1)
            if 'band_info' not in product_info_dict[product_name][scene_name].keys():
                product_info_dict[product_name][scene_name]['band_info'] = [band_name]
            else:
                product_info_dict[product_name][scene_name]['band_info'].append(band_name)
        for product, product_info in product_info_dict.copy().items():  # 遍历所有产品
            for scene, scene_info in product_info.copy().items():  # 遍历当前产品所有景, 检查每景的上传文件数目是否与预期一致
                if scene == 'size' or scene == 'unit' or scene == 'success_count':
                    continue
                scene_count = scene_info['success_count']
                if data_type != 'Modis':
                    if scene_count != self.band_count[data_type]:
                        # 当前景上传文件数目不一致
                        upload_bands = ','.join(product_info[scene]['band_info'])
                        self.handle_error(f"Error:Not all some files were successfully uploaded: {scene},"
                                          f" uploaded bands: {upload_bands}",
                                          False)
                    else:  # 当前景上传文件数目一致，更新产品的成功上传景数目
                        if 'success_count' not in product_info_dict[product].keys():
                            product_info_dict[product]['success_count'] = 1
                        else:
                            product_info_dict[product]['success_count'] += 1
                        self.log_progress(f"Scene {scene} has all Complete {scene_count} files.")
                else:
                    if product not in self.band_count[data_type].keys():  # 当前产品不在字典中, 默认完整，不检查
                        if 'success_count' not in product_info_dict[product].keys():  # 直接更新成功上传景数目
                            product_info_dict[product]['success_count'] = 1
                        else:
                            product_info_dict[product]['success_count'] += 1
                    else:  # 当前产品在字典中
                        if product_info[scene]['success_count'] != self.band_count[data_type][product]:
                            # 当前景上传文件数目与预期不一致
                            upload_bands = ','.join(product_info[scene]['band_info'])
                            self.handle_error(f"Error:Not all some files were successfully uploaded: {scene},"
                                              f" uploaded bands: {upload_bands}",
                                              False)
                        else:  # 当前景上传文件数目与预期一致，更新产品的成功上传景数目
                            if 'success_count' not in product_info_dict[product].keys():
                                product_info_dict[product]['success_count'] = 1
                            else:
                                product_info_dict[product]['success_count'] += 1
                            self.log_progress(f"Scene {scene} has all Complete {scene_count} files.")
        self.log_progress(f"Check uploaded files success.")
        total_count = 0
        for key, product_info in product_info_dict.items():
            total_count += product_info['success_count']
        self.log_progress(f"Total new scenes: {total_count}")
        if self.is_update_product_info:
            self.log_progress(f"Start update product info...")
            has_failed = False
            for product, product_info in product_info_dict.items():
                if not self.update_product_info(product, product_info['success_count'], product_info):
                    self.handle_error('Error updating product information.', False)
                    has_failed = True
            if not has_failed:
                self.log_progress(f"Update product size or amount success.")
        self.log_progress(f"{data_type} data pipeline finished.")
        self.close_logger()
        if retries > 5:
            return False
        return True

    def test_pipeline(self):
        import time
        for i in range(60):
            if self.stop_tag:
                break
            time.sleep(1)
