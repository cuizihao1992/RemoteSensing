import platform

from SatelliteDataUtils.RasterDataImporter.BaseRasterDataImporter import BaseRasterDataImporter
import logging
import os
import re
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir


class LandsatRasterDataImporter(BaseRasterDataImporter):
    def __init__(self, server_type='bos', object_key_list=None, local_file_path_list=None,
                 server_host="bj.bcebos.com", access_key_id='YOUR_ACCESS_KEY_ID',
                 secret_access_key='YOUR_SECRET_ACCESS_KEY', max_workers=16,
                 log_filename="Raster_debug.log", enable_logging=True, log_level=logging.INFO):
        if local_file_path_list is None:
            local_file_path_list = []
        if object_key_list is None:
            object_key_list = []
        self.object_key_list = object_key_list
        self.local_file_path_list = local_file_path_list
        # Call the constructor of the base class
        super(LandsatRasterDataImporter, self).__init__(server_type=server_type,
                                                        server_host=server_host,
                                                        access_key_id=access_key_id,
                                                        secret_access_key=secret_access_key,
                                                        max_workers=max_workers,
                                                        log_filename=log_filename,
                                                        enable_logging=enable_logging,
                                                        log_level=log_level)

    def upload_object(self, bucket_name='ogebos', base_path='Landsat/raw_scene/Landsat8/', row='', col='',
                      scene_name='', local_file_path=None):
        if isinstance(local_file_path, str):
            object_key = os.path.join(base_path, row, col, scene_name, os.path.basename(local_file_path))
            if platform.system() == 'Windows':
                object_key = object_key.replace('\\', '/')
            res = super().upload_object(bucket_name, object_key, local_file_path)
            if res is None:
                self.handle_error(f"Error uploading {os.path.basename(local_file_path)} to {object_key}.", False)
                return None
        else:
            self.handle_error(f'{local_file_path} TypeError: The type of local_file_path must be str.', False)
            return None
        return local_file_path

    def upload_landsat_object_multi(self, local_scene, bucket_name='ogebos'):
        if self.object_key_list:
            self.object_key_list = []
        if self.local_file_path_list:
            self.local_file_path_list = []
        scenes_dirs = None
        if isinstance(local_scene, str):
            try:
                scenes_dirs = get_file_or_dir(local_scene, 'dirs', None)
            except Exception as e:
                self.handle_error(f'"Error in searching {local_scene}: {str(e)}')
        elif isinstance(local_scene, list):
            scenes_dirs = local_scene
        else:
            self.handle_error(f'{local_scene} TypeError: The type of local_file_path_list must be list.')
        for scene_dir in scenes_dirs:
            try:
                scene = os.path.basename(scene_dir)
                pattern = re.compile(r'\w{4}_\w{4}_(\d{3})(\d{3})_\d{8}_\d{8}_\d{2}_\w{2}')
                match = pattern.search(scene)
                row = match.group(1)
                col = match.group(2)
                files = get_file_or_dir(scene_dir, 'all_files', ['.tif'])
                for file in files:
                    filename_pattern = re.compile(r'\w{4}_\w{4}_(\d{3})(\d{3})_\d{8}_\d{8}_\d{2}_\w{2}_B[^\s]+\.(tif)$')
                    if filename_pattern.match(os.path.basename(file)):
                        append_object_key = os.path.join('Landsat/raw_scene/Landsat8/', row, col, scene,
                                                         os.path.basename(file))
                        if platform.system() == 'Windows':
                            append_object_key = append_object_key.replace('\\', '/')
                        self.object_key_list.append(append_object_key)
                        self.local_file_path_list.append(file)
            except Exception as e:
                self.handle_error(f"Error processing scene directory {scene_dir}: {str(e)}", False)
        self.upload_object_multi(bucket_name, self.object_key_list, self.local_file_path_list)
        pass


if __name__ == '__main__':
    sentinel_raster_data_importer = LandsatRasterDataImporter()
    sentinel_raster_data_importer.upload_landsat_object_multi(
        [r'/mnt/storage/oge_cog_data/Utils/SatelliteDataUtils/Converter/landsat8-9_cog'
         r'/LC09_L1GT_127040_20220525_20230415_02_T2'])
