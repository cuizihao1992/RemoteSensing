import logging
import os
import platform
import re
import time
from SatelliteDataUtils.Converter.BaseConverter import BaseConverter
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_remove_file, safe_rename_file


class LandsatConverter(BaseConverter):
    def __init__(self, input_data, output_data, tile_size=256, scene_based=True, max_workers=16,
                 log_filename="COG_debug.log", enable_logging=True, log_level=logging.INFO):
        self.convert_input_data = input_data
        self.convert_output_data = output_data
        self.scene_based = scene_based  # 是否按照USGS给出的Landsat解压组织的文件目录
        super(LandsatConverter, self).__init__([], [], tile_size=tile_size, max_workers=max_workers,
                                               log_filename=log_filename, enable_logging=enable_logging,
                                               log_level=log_level)

    def convert_to_cog(self, input_file, output_file, tile_size, log_filename='debug.log', log_level=logging.INFO):
        self.reset_logger(log_filename, log_level)
        if os.path.exists(output_file):  # 如果输出文件已经存在，则删除
            safe_remove_file(output_file)
        if platform.system() == 'Windows':  # 如果是Windows系统，将tif文件后缀改为tiff(windows 不区分拓展名大小写)
            output_file = output_file.replace('.tif', '.tiff')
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
        start_time = time.time()
        if os.path.isfile(self.convert_input_data) and os.path.isfile(self.convert_output_data):
            self.convert_to_cog(self.convert_input_data, self.convert_output_data, self.tile_size)
        elif os.path.isdir(self.convert_input_data) and os.path.isfile(self.convert_output_data):
            self.handle_error(f"Input {self.convert_input_data} is a directory, "
                              f"but output {self.convert_output_data} is a file. "
                              f"Please provide a valid output directory.")
        elif os.path.isfile(self.convert_input_data) and os.path.isdir(self.convert_output_data):
            self.handle_error(f"Input is {self.convert_input_data} a file, "
                              f"but output {self.convert_output_data} is a directory. "
                              f"Please provide a valid output file path.")
        else:
            if self.scene_based:
                scenes_dir = get_file_or_dir(self.convert_input_data, 'dirs', None)
                input_path_list = []
                output_path_list = []
                for scene in scenes_dir:
                    scene_name = os.path.basename(scene)
                    scene_files = get_file_or_dir(scene, 'all_files', ['.tif', '.TIF'])
                    for file in scene_files:
                        filename_pattern = re.compile(scene_name + r'_B[^\s]+\.TIF$')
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
                filename_pattern = re.compile(r'^\w{4}_\w{4}_\d{6}_\d{8}_\d{8}_\d{2}_\w{2}_B\d+\.(TIF|tif)$')
                input_path_list = get_file_or_dir(self.convert_input_data, 'all_files',
                                                  ['.tif', '.TIF'])
                # 过滤出符合文件名模式的文件路径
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
        self.convert_to_cog_multi()
        end_time = time.time()
        self.log_progress(f"COG conversion running time: {end_time - start_time} Seconds")


if __name__ == '__main__':
    input_path = r'D:\Desktop\test_data\landsat'
    output_path = r'./landsat8-9_cog'

    converter = LandsatConverter(input_path, output_path)
    converter.run_conversion()
