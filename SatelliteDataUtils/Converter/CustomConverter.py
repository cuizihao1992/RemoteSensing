import logging
import os
import platform
import re
import time
from SatelliteDataUtils.Converter.BaseConverter import BaseConverter
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, safe_remove_file, safe_rename_file


class CustomConverter(BaseConverter):
    def __init__(self, input_data, output_data,
                 tile_size=256, max_workers=16,
                 log_filename="COG_debug.log", enable_logging=True, log_level=logging.INFO):
        self.convert_input_data = input_data
        self.convert_output_data = output_data
        super(CustomConverter, self).__init__([], [], tile_size=tile_size, max_workers=max_workers,
                                              log_filename=log_filename, enable_logging=enable_logging,
                                              log_level=log_level)

    def convert_to_cog(self, input_file, output_file, tile_size, log_filename='debug.log', log_level=logging.INFO):
        self.reset_logger(log_filename, log_level)
        if os.path.exists(output_file):  # 如果输出文件已经存在，则删除
            safe_remove_file(output_file)
        if os.path.exists(os.path.dirname(output_file)) is False:
            os.makedirs(os.path.dirname(output_file), exist_ok=True)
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

    def set_cog_path_list(self):
        input_path_list = get_file_or_dir(self.convert_input_data, 'all_files',
                                          ['.TIF', '.tif'])
        filter_input_list = []
        output_path_list = []
        for file in input_path_list:
            relative_path = None
            if file.startswith(self.convert_input_data):
                relative_path = file.replace(self.convert_input_data, '')
            if relative_path is not None:
                if os.path.isabs(relative_path):
                    # 如果relative_path是绝对路径，去掉前导斜杠
                    relative_path = os.path.relpath(relative_path, '/')
                output_path_list.append(
                    os.path.join(self.convert_output_data, relative_path))
                filter_input_list.append(file)
        self.input_data_list = filter_input_list
        self.output_data_list = output_path_list
        return filter_input_list, output_path_list

    def run_conversion(self):
        start_time = time.time()
        if len(self.input_data_list) == 0 or len(self.output_data_list) == 0:
            self.set_cog_path_list()
        self.convert_to_cog_multi()
        end_time = time.time()
        self.log_progress(f"COG conversion running time: {end_time - start_time} Seconds")


if __name__ == "__main__":
    t0 = time.time()
    converter = CustomConverter(input_data='/mnt/storage/oge/origin',
                                output_data='/mnt/storage/oge/origin/DOM_COG',
                                tile_size=256, max_workers=16,
                                log_filename='COG_debug.log', enable_logging=True, log_level=logging.INFO)


    converter.convert_to_cog(r'D:\temp\in\GF_0.5_Shandong_Jinan_2022_0707_R0_2_6.tif',
                             r'D:\temp\out\GF_0.5_Shandong_Jinan_2022_0707_R0_2_6_cog.tif', 256)
    print(time.time()-t0)