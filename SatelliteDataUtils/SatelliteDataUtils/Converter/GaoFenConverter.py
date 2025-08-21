import logging
import os
import platform
import re
import time
from osgeo import gdal
from SatelliteDataUtils.Converter.BaseConverter import BaseConverter
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_make_dir, safe_remove_file, \
    safe_rename_file, is_file_in_use

gdal.DontUseExceptions()


class GaoFenConverter(BaseConverter):
    def __init__(self, input_data, output_data, tile_size=256, scene_based=True, max_workers=16,
                 log_filename="COG_debug.log", enable_logging=True, log_level=logging.INFO):
        self.convert_input_data = input_data
        self.convert_output_data = output_data
        self.band_index_list = []
        self.band_dict = {
            'GF6': ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'VAA', 'VZA', 'SAA', 'SZA', 'QA']
        }
        self.scene_based = scene_based
        super(GaoFenConverter, self).__init__([], [], tile_size=tile_size, max_workers=max_workers,
                                              log_filename=log_filename, enable_logging=enable_logging,
                                              log_level=log_level)

    @staticmethod
    def fetch_product_name(scene_name):
        pattern = re.compile(r'^(\w{3})_\w{3}_\w\d+(\.\d+)?_\w\d+(\.\d+)?_\d{8}_\w{3}\d{10}')
        if pattern.match(scene_name):
            return pattern.search(scene_name).group(1)


    def split_multiband_tiff(self, input_tiff_path, output_dir_or_file):
        # Open the multiband TIF file in read-only mode
        filename, _ = os.path.splitext(os.path.basename(input_tiff_path))
        if '_TOA_Addmetadata_ORT' in filename:
            filename = filename.replace('_TOA_Addmetadata_ORT', '')
        dataset = gdal.Open(input_tiff_path, gdal.GA_ReadOnly)
        if not dataset:
            self.handle_error(f'Unable to open file: {input_tiff_path}', False)
            return None
        # Get the product name
        product_name = self.fetch_product_name(os.path.basename(input_tiff_path))
        # Get the output directory or file
        output_tiff_file = None
        if output_dir_or_file.endswith('.tif') or output_dir_or_file.endswith('.TIF'):
            output_tiff_file = output_dir_or_file
            output_directory = os.path.dirname(output_dir_or_file)  # Get the directory of the output file
        else:
            output_directory = output_dir_or_file
        # Ensure the output directory exists
        if not os.path.exists(output_directory):
            safe_make_dir(output_directory)
        # fetch a single band
        if output_tiff_file is not None:
            filename_pattern = re.compile(r'-([^\s]+)\.(TIF|tif)$')
            match = filename_pattern.search(os.path.basename(output_tiff_file))
            if match:
                # 获取波段名, 如B1、VAA
                band = filename_pattern.search(os.path.basename(output_tiff_file)).group(1)
                if '_' in band:
                    band = band.split('_')[-1]
                band_index = None
                # 查询波段名所在索引位置
                for query_item_index in range(len(self.band_dict[product_name])):
                    if self.band_dict[product_name][query_item_index] == band:
                        band_index = query_item_index + 1
                        break
                if band_index is None:
                    self.handle_error(f'output file band not found, band: {band},'
                                      f'problem output file: {output_tiff_file}', False)
                    return None
                # Get each band
                srcband = dataset.GetRasterBand(band_index)
                if not srcband:
                    self.handle_error(f'Unable to get band: {band}', False)
                    return None
                # Create single-band TIF file
                driver = gdal.GetDriverByName('GTiff')
                outdataset = driver.Create(output_tiff_file, dataset.RasterXSize, dataset.RasterYSize, 1,
                                           srcband.DataType)
                if not outdataset:
                    self.handle_error(f'Unable to create output file: {output_tiff_file}', False)
                    return None
                outdataset.GetRasterBand(1).WriteArray(srcband.ReadAsArray())
                outdataset.SetGeoTransform(dataset.GetGeoTransform())
                outdataset.SetProjection(dataset.GetProjection())
                outdataset.FlushCache()
                if is_file_in_use(output_tiff_file):
                    self.handle_error(f'File is in use: {output_tiff_file}', False)
                    return None
                self.log_progress(f'{filename}_{band} saved as {output_tiff_file}')
                return 'success'
            else:
                self.handle_error(f'Invalid output file: {output_tiff_file}', False)
                return None
        # split all bands
        # Get the number of bands
        band_count = dataset.RasterCount
        for band in range(1, band_count + 1):
            # Get each band
            srcband = dataset.GetRasterBand(band)
            if not srcband:
                self.handle_error(f'Unable to get band: {band}', False)
                return None
            # Create single-band TIF file
            band_name = self.band_dict[product_name][band - 1]
            output_tiff_path = os.path.join(output_directory, f'{filename}_{band_name}.tif')
            driver = gdal.GetDriverByName('GTiff')
            outdataset = driver.Create(output_tiff_path, dataset.RasterXSize, dataset.RasterYSize, 1, srcband.DataType)
            if not outdataset:
                self.handle_error(f'Unable to create output file: {output_tiff_path}', False)
                return None
            outdataset.GetRasterBand(1).WriteArray(srcband.ReadAsArray())
            outdataset.SetGeoTransform(dataset.GetGeoTransform())
            outdataset.SetProjection(dataset.GetProjection())
            outdataset.FlushCache()
            if is_file_in_use(output_tiff_path):
                self.handle_error(f'File is in use: {output_tiff_path}', False)
                return None
            self.log_progress(f'{filename}_{band_name} saved as {output_tiff_path}')
        return 'success'

    def convert_to_cog(self, input_file, output_file, tile_size,
                       log_filename='COG_debug.log', log_level=logging.INFO):
        # 创建进程日志
        self.reset_logger(log_filename, log_level)
        if os.path.exists(output_file):  # 如果输出文件已经存在，则删除
            safe_remove_file(output_file)
        if not os.path.exists(os.path.dirname(output_file)):
            safe_make_dir(os.path.dirname(output_file))
        filename = os.path.basename(output_file)
        tmp_output_file = os.path.join(os.path.dirname(input_file), 'single_band', filename)
        self.split_multiband_tiff(input_file, tmp_output_file)
        input_file = tmp_output_file
        res = super().convert_to_cog(input_file, output_file, tile_size)
        if res is None:
            self.handle_error(f'Error occurred while converting GeoTIFF to COG: '
                              f'{os.path.basename(input_file)}', False)
            return None
        else:
            self.log_progress(
                f"Successfully converted {os.path.basename(input_file)} to COG: {os.path.basename(output_file)}")
        # noinspection DuplicatedCode
        if platform.system() == 'Windows':
            if os.path.exists(output_file):
                safe_rename_file(output_file, output_file.replace('.tiff', '.tif'))
        if platform.system() == 'Windows':
            output_file = output_file.replace('.tiff', '.tif')
        rm_overview_tif_path = output_file.replace('.tif', '_tmp.tif')
        if rm_overview_tif_path is not None and os.path.exists(rm_overview_tif_path):
            safe_remove_file(rm_overview_tif_path)

        extensions_to_remove = [".ovr", ".aux.xml", ".IMD"]
        for extension in extensions_to_remove:
            file_path = input_file + extension
            if file_path is not None and os.path.exists(file_path):
                safe_remove_file(file_path)
            file_path = output_file + extension
            if file_path is not None and os.path.exists(file_path):
                safe_remove_file(file_path)
            file_path = rm_overview_tif_path + extension
            if file_path is not None and os.path.exists(file_path):
                safe_remove_file(file_path)

            file_path = os.path.splitext(output_file)[0] + extension
            if file_path is not None and os.path.exists(file_path):
                safe_remove_file(file_path)
            file_path = os.path.splitext(rm_overview_tif_path)[0] + extension
            if file_path is not None and os.path.exists(file_path):
                safe_remove_file(file_path)
        return output_file

    def run_conversion(self, new_extension='.tif'):
        if not new_extension.startswith("."):
            new_extension = "." + new_extension
        start_time = time.time()
        if os.path.isfile(self.convert_input_data) and os.path.isfile(self.convert_output_data):
            self.handle_error(f"Input {self.convert_input_data} and output {self.convert_output_data} "
                              f"are both files. Please provide a valid output directory.")
        elif os.path.isdir(self.convert_input_data) and os.path.isfile(self.convert_output_data):
            self.handle_error(f"Input {self.convert_input_data} is a directory, "
                              f"but output {self.convert_output_data} is a file. "
                              f"Please provide a valid output directory.")
        elif os.path.isfile(self.convert_input_data) and os.path.isdir(self.convert_output_data):
            filename, ext = os.path.splitext(os.path.basename(self.convert_input_data))
            filename = filename.replace('_TOA_Addmetadata_ORT', '')
            scene_name = filename
            product_name = self.fetch_product_name(filename)
            for band in self.band_dict[product_name]:
                input_file = self.convert_input_data
                output_file = os.path.join(self.convert_output_data, scene_name, filename + '_' + band + new_extension)
                self.convert_to_cog(input_file, output_file, 256)
        else:
            if self.scene_based:
                scenes_dir = get_file_or_dir(self.convert_input_data, 'dirs', None)
                input_path_list = []
                output_path_list = []
                for scene in scenes_dir:
                    scene_name = os.path.basename(scene)
                    product_name = self.fetch_product_name(scene_name)
                    scene_files = [file for file in os.listdir(scene) if file.endswith('.tif') or file.endswith('.TIF')]
                    for file in scene_files:
                        filename_pattern = re.compile(scene_name + r'-\d_[^\s]+\.(TIF|tif)$')
                        if filename_pattern.match(os.path.basename(file)):
                            bands = self.fetch_tif_band_count(os.path.join(scene, file))
                            for band in range(bands):
                                band_name = self.band_dict[product_name][band]
                                input_path_list.append(os.path.join(scene, file))
                                file_name, file_extension = os.path.splitext(os.path.basename(file))
                                file_name = file_name.replace('_TOA_Addmetadata_ORT', '')
                                if new_extension:
                                    output_path_list.append(
                                        os.path.join(self.convert_output_data, file_name,
                                                     file_name + '_' + band_name + new_extension))
                                else:
                                    output_path_list.append(
                                        os.path.join(self.convert_output_data, file_name,
                                                     file_name + '_' + band_name + file_extension))
                self.input_data_list = input_path_list
                self.output_data_list = output_path_list
            else:
                self.input_data_list = []
                self.output_data_list = []
                filename_pattern = re.compile(r'^(\w{3})_\w{3}_\w\d+(\.\d+)?_\w\d+(\.\d+)?_\d{8}_\w{3}\d{10}-\d_[^\s]+\.(TIF|tif)$')
                input_path_list = get_file_or_dir(self.convert_input_data, 'all_files',
                                                  ['.tif', '.TIF'])
                # 过滤出符合文件名模式的文件路径
                filtered_input_path_list = [path for path in input_path_list
                                            if filename_pattern.match(os.path.basename(path))]
                for file in filtered_input_path_list:
                    scene_pattern = re.compile(r'^(\w{3})_\w{3}_\w\d+(\.\d+)?_\w\d+(\.\d+)?_\d{8}_\w{3}\d{10}-\d')
                    match = scene_pattern.search(os.path.basename(file))
                    if not match:
                        continue
                    scene_name = match.group()
                    product_name = self.fetch_product_name(scene_name)
                    for band in self.band_dict[product_name]:
                        self.input_data_list.append(file)
                        self.output_data_list.append(os.path.join(self.convert_output_data, scene_name, scene_name + '_' + band + new_extension))
        self.convert_to_cog_multi()
        end_time = time.time()
        self.log_progress(f"COG conversion running time: {end_time - start_time} Seconds")


if __name__ == '__main__':
    input_path = r'./GaoFen_preprocess'
    output_path = r'./GaoFen_cog'
    converter = GaoFenConverter(input_path, output_path, scene_based=True, max_workers=1)
    converter.run_conversion()
