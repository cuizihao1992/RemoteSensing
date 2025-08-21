import re
from osgeo import gdal
from SatelliteDataUtils.Converter.BaseConverter import BaseConverter
import os
import time
import logging
import platform
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_remove_file, safe_rename_file, is_file_in_use, safe_make_dir


class SentinelConverter(BaseConverter):
    def __init__(self, convert_input, convert_output, tile_size=256, process_dir_based=True, max_workers=16,
                 only_jp2_to_tif=False,
                 log_filename="COG_debug.log", enable_logging=True, log_level=logging.INFO):
        self.convert_input_data = convert_input
        self.convert_output_data = convert_output
        self.process_dir_based = process_dir_based  # 是否按照预处理的数据目录给出 (只保留jp2和MTD_TL.xml)
        self.only_jp2_to_tif = only_jp2_to_tif
        super(SentinelConverter, self).__init__([], [], tile_size=tile_size, max_workers=max_workers,
                                                log_filename=log_filename, enable_logging=enable_logging,
                                                log_level=log_level)

    def jp2_to_geotiff(self, input_jp2_file, output_geotiff_file):
        # Open the JP2 file
        jp2_dataset = gdal.Open(input_jp2_file)
        if jp2_dataset is None:
            self.handle_error(f'Unable to open JP2 file: {input_jp2_file}', False)
            return None
        # Create GeoTIFF file driver
        driver = gdal.GetDriverByName('GTiff')
        if driver is None:
            self.handle_error('Unable to create GeoTIFF file driver', False)
            return None
        # Get projection and geo_transform information from JP2
        projection = jp2_dataset.GetProjection()
        geo_transform = jp2_dataset.GetGeoTransform()
        # Create output GeoTIFF file
        geotiff_dataset = driver.Create(output_geotiff_file, jp2_dataset.RasterXSize,
                                        jp2_dataset.RasterYSize, jp2_dataset.RasterCount,
                                        jp2_dataset.GetRasterBand(1).DataType)
        if geotiff_dataset is None:
            self.handle_error(f'Unable to create GeoTIFF file: {output_geotiff_file}', False)
            return None
        # noinspection DuplicatedCode
        try:
            # Write JP2 data into GeoTIFF file
            for i in range(1, jp2_dataset.RasterCount + 1):
                band = jp2_dataset.GetRasterBand(i)
                geotiff_band = geotiff_dataset.GetRasterBand(i)
                data = band.ReadAsArray()
                geotiff_band.WriteArray(data)
                nodata_value = band.GetNoDataValue()
                if nodata_value is not None:
                    geotiff_band.SetNoDataValue(float(nodata_value))
                geotiff_band.FlushCache()
            # Set projection and geo_transform information
            geotiff_dataset.SetProjection(projection)
            geotiff_dataset.SetGeoTransform(geo_transform)
            # cleaning ovr files
            extensions_to_remove = [".ovr"]
            for extension in extensions_to_remove:
                file_path = output_geotiff_file + extension
                if os.path.exists(file_path):
                    safe_remove_file(file_path)
            if geotiff_dataset is not None:
                geotiff_dataset.FlushCache()
            geotiff_dataset = None
            if is_file_in_use(output_geotiff_file):
                self.handle_error(f'Unable to Create TIF file.', False)
                return None
            return 'Success'
        except Exception as e:
            self.handle_error(f'Error occurred while converting JP2 to GeoTIFF: {str(e)}', False)
            return None

    def merge_RGB_geotiff(self, red_input_file, green_input_file, blue_input_file, output_file, remove_tmp_tif_files=True):
        if not os.path.exists(os.path.dirname(output_file)):
            safe_make_dir(os.path.dirname(output_file))
        if os.path.exists(output_file):
            safe_remove_file(output_file)
        # 打开红色、绿色和蓝色波段的GeoTIFF文件, 如果是JP2文件则先转换为GeoTIFF文件
        if red_input_file.endswith('.JP2') or red_input_file.endswith('.jp2'):
            red_output_file = red_input_file.replace('.JP2', '.TIF').replace('.jp2', '.TIF')
            if self.jp2_to_geotiff(red_input_file, red_output_file) is None:
                self.handle_error(f'Error occurred while converting JP2 to GeoTIFF: {os.path.basename(red_input_file)}', False)
                return None
            red_input_file = red_output_file
        red_dataset = gdal.Open(red_input_file)
        if red_dataset is None:
            self.handle_error(f'Unable to open GeoTIFF file: {red_input_file}', False)
            return None

        if green_input_file.endswith('.JP2') or green_input_file.endswith('.jp2'):
            green_output_file = green_input_file.replace('.JP2', '.TIF').replace('.jp2', '.TIF')
            if self.jp2_to_geotiff(green_input_file, green_output_file) is None:
                self.handle_error(f'Error occurred while converting JP2 to GeoTIFF: {os.path.basename(green_input_file)}', False)
                return None
            green_input_file = green_output_file
        green_dataset = gdal.Open(green_input_file)
        if green_dataset is None:
            self.handle_error(f'Unable to open GeoTIFF file: {green_input_file}', False)

        if blue_input_file.endswith('.JP2') or blue_input_file.endswith('.jp2'):
            blue_output_file = blue_input_file.replace('.JP2', '.TIF').replace('.jp2', '.TIF')
            if self.jp2_to_geotiff(blue_input_file, blue_output_file) is None:
                self.handle_error(f'Error occurred while converting JP2 to GeoTIFF: {os.path.basename(blue_input_file)}', False)
                return None
            blue_input_file = blue_output_file
        blue_dataset = gdal.Open(blue_input_file)
        if blue_dataset is None:
            self.handle_error(f'Unable to open GeoTIFF file: {blue_input_file}', False)

        # 获取红色、绿色和蓝色波段数据
        red_band = red_dataset.GetRasterBand(1)
        green_band = green_dataset.GetRasterBand(1)
        blue_band = blue_dataset.GetRasterBand(1)

        # 创建输出GeoTIFF文件
        driver = gdal.GetDriverByName('GTiff')
        output_dataset = driver.Create(output_file, red_dataset.RasterXSize, red_dataset.RasterYSize, 3,
                                       gdal.GDT_Float32)
        if output_dataset is None:
            self.handle_error(f'无法创建GeoTIFF文件：{output_file}', False)
            return None

        # 写入红色、绿色和蓝色波段数据到输出文件
        output_dataset.GetRasterBand(1).WriteArray(red_band.ReadAsArray())
        output_dataset.GetRasterBand(2).WriteArray(green_band.ReadAsArray())
        output_dataset.GetRasterBand(3).WriteArray(blue_band.ReadAsArray())

        # 设置地理参考信息和投影信息
        output_dataset.SetProjection(red_dataset.GetProjection())
        output_dataset.SetGeoTransform(red_dataset.GetGeoTransform())
        output_dataset.FlushCache()
        if is_file_in_use(output_file):
            self.handle_error(f'Unable to Create TIF file.', False)
            return None
        # 关闭数据集
        output_dataset = None
        red_dataset = None
        green_dataset = None
        blue_dataset = None
        if remove_tmp_tif_files:
            safe_remove_file(red_input_file)
            safe_remove_file(green_input_file)
            safe_remove_file(blue_input_file)
        return output_file

    def run_RGB_conversion(self, remove_tmp_tif_files=True):
        if self.process_dir_based:
            scenes_dir = get_file_or_dir(self.convert_input_data, 'dirs')
            for scene in scenes_dir:
                pattern = re.compile(r'^\w{3}_\w{6}_(\d{8}T\d{6})_\w{5}_\w{4}_(\w{6})_\d{8}T\d{6}')
                match = pattern.search(os.path.basename(scene))
                if match is None:
                    continue
                blue_file_prefix = match.group(2) + '_' + match.group(1) + r'_B02+\.(JP2|jp2)$'
                green_file_prefix = match.group(2) + '_' + match.group(1) + r'_B03+\.(JP2|jp2)$'
                red_file_prefix = match.group(2) + '_' + match.group(1) + r'_B04+\.(JP2|jp2)$'
                scene_files = get_file_or_dir(scene, 'all_files', ['.JP2', '.jp2'])
                red_input_file = None
                green_input_file = None
                blue_input_file = None
                for file in scene_files:
                    filename = os.path.basename(file)
                    if re.match(red_file_prefix, filename):
                        red_input_file = file
                    elif re.match(green_file_prefix, filename):
                        green_input_file = file
                    elif re.match(blue_file_prefix, filename):
                        blue_input_file = file
                if red_input_file is not None and green_input_file is not None and blue_input_file is not None:
                    output_file = os.path.join(self.convert_output_data, os.path.basename(scene) + '_RGB.TIF')
                    self.merge_RGB_geotiff(red_input_file, green_input_file, blue_input_file, output_file, remove_tmp_tif_files)
                else:
                    self.handle_error(f'Error: RGB bands not found in {os.path.basename(scene)}', False)
        else:
            scene = self.convert_input_data
            pattern = re.compile(r'^\w{3}_\w{6}_(\d{8}T\d{6})_\w{5}_\w{4}_(\w{6})_\d{8}T\d{6}')
            match = pattern.search(os.path.basename(scene))
            if match is None:
                self.handle_error(f'Error: Invalid scene name: {os.path.basename(scene)}', False)
                return None
            blue_file_prefix = match.group(2) + '_' + match.group(1) + r'_B02+\.(JP2|jp2)$'
            green_file_prefix = match.group(2) + '_' + match.group(1) + r'_B03+\.(JP2|jp2)$'
            red_file_prefix = match.group(2) + '_' + match.group(1) + r'_B04+\.(JP2|jp2)$'
            scene_files = get_file_or_dir(scene, 'all_files', ['.JP2', '.jp2'])
            red_input_file = None
            green_input_file = None
            blue_input_file = None
            for file in scene_files:
                filename = os.path.basename(file)
                if re.match(red_file_prefix, filename):
                    red_input_file = file
                elif re.match(green_file_prefix, filename):
                    green_input_file = file
                elif re.match(blue_file_prefix, filename):
                    blue_input_file = file
            if red_input_file is not None and green_input_file is not None and blue_input_file is not None:
                output_file = os.path.join(self.convert_output_data, os.path.basename(scene) + '_RGB.TIF')
                self.merge_RGB_geotiff(red_input_file, green_input_file, blue_input_file, output_file,
                                       remove_tmp_tif_files)
            else:
                self.handle_error(f'Error: RGB bands not found in {os.path.basename(scene)}', False)

    def convert_to_cog(self, input_file, output_file, tile_size, log_filename='debug.log', log_level=logging.INFO):
        self.reset_logger(log_filename, log_level)
        if os.path.exists(output_file):  # 如果输出文件已经存在，则删除
            safe_remove_file(output_file)
        filename, extension = os.path.splitext(os.path.basename(input_file))
        if extension in ['.JP2', '.jp2']:
            input_jp2_file = input_file
            if self.only_jp2_to_tif:
                output_tif_file = output_file
            else:
                output_tif_file = os.path.join(os.path.dirname(input_file), filename + '.TIF')
            if self.jp2_to_geotiff(input_jp2_file, output_tif_file) is None:
                self.handle_error(f'Error occurred while converting JP2 to GeoTIFF: '
                                  f'{os.path.basename(input_jp2_file)}', False)
                return None
            if self.only_jp2_to_tif:
                return output_tif_file
            input_file = output_tif_file
        if platform.system() == 'Windows':  # 如果是Windows系统，将tif文件后缀改为tiff(windows 不区分拓展名大小写)
            output_file = output_file.replace('.tif', '.tiff')
        res = super().convert_to_cog(input_file, output_file, tile_size)
        if res is None:
            self.handle_error(f'Error occurred while converting GeoTIFF to COG: '
                              f'{os.path.basename(input_file)}', False)
            return None
        else:
            self.log_progress(f"Successfully converted {os.path.basename(input_file)} to COG: {os.path.basename(output_file)}")
        if os.path.exists(input_file) and input_file.endswith('.TIF'):  # 删除临时生成的tif文件
            safe_remove_file(input_file)
        if platform.system() == 'Windows':
            if os.path.exists(output_file):
                safe_rename_file(output_file, output_file.replace('.tiff', '.tif'))
        if platform.system() == 'Windows':
            output_file = output_file.replace('.tiff', '.tif')
        rm_overview_tif_path = output_file.replace('.tif', '_tmp.tif')
        if rm_overview_tif_path is not None and os.path.exists(rm_overview_tif_path):
            safe_remove_file(rm_overview_tif_path)
        extensions_to_remove = [".ovr", ".aux.xml"]
        for extension in extensions_to_remove:
            file_path = input_file + extension
            if file_path is not None and os.path.exists(file_path):
                safe_remove_file(file_path)
        return output_file

    def run_conversion(self, new_extension='.tif'):
        start_time = time.time()
        if os.path.isfile(self.convert_input_data):
            if not self.convert_output_data.endswith(new_extension):
                file_name, _ = os.path.splitext(os.path.basename(self.convert_input_data))
                self.convert_output_data = os.path.join(self.convert_output_data,
                                                        os.path.basename(file_name) + new_extension)
            self.convert_to_cog(self.convert_input_data, self.convert_output_data, self.tile_size)
        elif os.path.isdir(self.convert_input_data):
            if self.process_dir_based:
                scenes_dir = get_file_or_dir(self.convert_input_data, 'dirs', None)
                input_path_list = []
                output_path_list = []
                for scene in scenes_dir:
                    scene_name = os.path.basename(scene)
                    try:
                        pattern = re.compile(r'^\w{3}_\w{6}_(\d{8}T\d{6})_\w{5}_\w{4}_(\w{6})_\d{8}T\d{6}')
                        match = pattern.search(scene_name)
                        file_prefix = match.group(2) + '_' + match.group(1)
                    except AttributeError as ae:
                        self.handle_error(f"Error {scene_name} extracting file_prefix from scene_name. {str(ae)}",
                                          False)
                        continue
                    except IndexError as ie:
                        self.handle_error(f"{scene_name} IndexError: {str(ie)}", False)
                        continue
                    scene_files = get_file_or_dir(scene, 'all_files', ['.JP2', '.jp2'])
                    for file in scene_files:
                        filename_pattern = re.compile(file_prefix + r'_B[^\s]+\.(JP2|jp2)$')
                        # noinspection DuplicatedCode
                        if filename_pattern.match(os.path.basename(file)):
                            input_path_list.append(file)
                            file_name, file_extension = os.path.splitext(os.path.basename(file))
                            if new_extension:
                                if not new_extension.startswith("."):
                                    new_extension = "." + new_extension
                                output_path_list.append(
                                    os.path.join(self.convert_output_data, scene_name, file_name + new_extension))
                            else:
                                output_path_list.append(
                                    os.path.join(self.convert_output_data, scene_name, file_name + file_extension))
                self.input_data_list = input_path_list
                self.output_data_list = output_path_list
            else:
                filename_pattern = re.compile(r'^\w{6}_\d{8}T\d{6}_B[^\s]+\.(JP2|jp2)$')
                input_path_list = get_file_or_dir(self.convert_input_data, 'all_files',
                                                  ['.jp2', '.JP2'])
                # 过滤出符合文件名模式的文件路径
                # noinspection DuplicatedCode
                filtered_input_path_list = [path for path in input_path_list
                                            if filename_pattern.match(os.path.basename(path))]
                output_path_list = []
                for file in filtered_input_path_list:
                    file_name, file_extension = os.path.splitext(os.path.basename(file))
                    if new_extension:
                        if not new_extension.startswith("."):
                            new_extension = "." + new_extension
                        output_path_list.append(
                            os.path.join(self.convert_output_data, file_name + new_extension))
                    else:
                        output_path_list.append(
                            os.path.join(self.convert_output_data, file_name + file_extension))
                self.input_data_list = filtered_input_path_list
                self.output_data_list = output_path_list
        else:
            self.handle_error(f"Invalid input data: {self.convert_input_data}, must be a file or directory.")
            return
        self.convert_to_cog_multi()
        end_time = time.time()
        self.log_progress(f"COG conversion running time: {end_time - start_time} Seconds")


if __name__ == '__main__':
    input_path = r'D:\Desktop\SatelliteDataUtils\service\sentinel2'
    output_path = r'D:\Desktop\sentinel2'

    converter = SentinelConverter(input_path, output_path, 256, True, 1, False)
    # converter.run_RGB_conversion()
    converter.run_conversion()
