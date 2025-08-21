import platform
from SatelliteDataUtils.RasterDataImporter.BaseRasterDataImporter import BaseRasterDataImporter
import logging
import os
import re
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir


class CustomRasterDataImporter(BaseRasterDataImporter):
    def __init__(self, server_type='bos', object_key_list=None, local_file_path_list=None,
                 s3_path=None,
                 server_host="bj.bcebos.com", access_key_id='YOUR_ACCESS_KEY_ID',
                 secret_access_key='YOUR_SECRET_ACCESS_KEY', max_workers=16,
                 log_filename="Raster_debug.log", enable_logging=True, log_level=logging.INFO):
        if local_file_path_list is None:
            local_file_path_list = []
        if object_key_list is None:
            object_key_list = []
        self.object_key_list = object_key_list
        self.local_file_path_list = local_file_path_list
        self.s3_path = s3_path
        # Call the constructor of the base class
        super(CustomRasterDataImporter, self).__init__(server_type=server_type,
                                                       server_host=server_host,
                                                       access_key_id=access_key_id,
                                                       secret_access_key=secret_access_key,
                                                       max_workers=max_workers,
                                                       log_filename=log_filename,
                                                       enable_logging=enable_logging,
                                                       log_level=log_level)

    def upload_object(self, bucket_name='ogebos', object_key='', local_file_path='', **kwargs):
        if isinstance(local_file_path, str):

            if self.s3_path is not None and self.s3_path != '':
                object_key = object_key.lstrip('/')
                object_key = os.path.join(self.s3_path, object_key)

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
