#!/usr/bin/env python
# coding=utf-8
import concurrent.futures
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
import logging
from baidubce.bce_client_configuration import BceClientConfiguration
from baidubce.auth.bce_credentials import BceCredentials
from baidubce.services.bos.bos_client import BosClient
import os
import hashlib
import base64
from abc import ABC
from baidubce import exception
from minio import Minio, S3Error


class BaseRasterDataImporter(BaseLogger, ABC):
    def __init__(self, server_type='bos', server_host="bj.bcebos.com", access_key_id='YOUR_ACCESS_KEY_ID',
                 secret_access_key='YOUR_SECRET_ACCESS_KEY', max_workers=16,
                 log_filename="Raster_debug.log", enable_logging=True, log_level=logging.DEBUG):
        self.client = None
        self.max_workers = max_workers
        # 设置Client的Host，Access Key ID和Secret Access Key
        self.server_host = server_host
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        super(BaseRasterDataImporter, self).__init__(log_filename, enable_logging, log_level)
        if server_type.lower() not in ['bos', 'minio']:
            self.log_warning(f"Server type {server_type} is not supported, use bos as default.")
            self.server_type = 'bos'
        else:
            self.server_type = server_type.lower()
        self.init_client()

    def init_client(self):
        if self.server_type == 'bos':
            # 创建BceClientConfiguration
            config = BceClientConfiguration(credentials=BceCredentials(self.access_key_id, self.secret_access_key),
                                            endpoint=self.server_host)
            # 新建Client
            self.client = BosClient(config)
        elif self.server_type == 'minio':
            self.client = Minio(self.server_host, access_key=self.access_key_id, secret_key=self.secret_access_key, secure=False)
        else:
            self.handle_error(f"init client failed, server type {self.server_type} is not supported.")

    # 检查对象服务器中文件的存在性
    def check_object_exists(self, bucket_name, object_key, file_name):
        def minio_calc_etag(input_file, partsize=5242880):  # 计算minio下本地文件上传后的MD5值
            md5_digests = []
            with open(input_file, 'rb') as f:
                for chunk in iter(lambda: f.read(partsize), b''):
                    md5_digests.append(hashlib.md5(chunk).digest())
            return hashlib.md5(b''.join(md5_digests)).hexdigest() + '-' + str(len(md5_digests))

        def bos_calc_md5(input_file, buf_size=8192):  # 计算bos下本地文件上传后的MD5值
            with open(input_file, 'rb') as fp:
                md5 = hashlib.md5()
                while True:
                    bytes_to_read = buf_size
                    buf = fp.read(bytes_to_read)
                    if not buf:
                        break
                    md5.update(buf)
                return base64.standard_b64encode(md5.digest())

        if self.server_type == 'minio':
            try:
                content_md5 = minio_calc_etag(file_name)
            except Exception as e:
                self.handle_error(f"An unexpected minio_calc_etag error occurred: {str(e)}", False)
                return 'error', None
            try:
                object_info = self.client.stat_object(bucket_name, object_key)
                if object_info.etag == content_md5:
                    self.log_progress(f"Uploaded: The same object {file_name} has already been uploaded.")
                    return 'uploaded', content_md5
                else:
                    self.log_progress(f'Reupload: The object {file_name} MD5 value is different.')
                    return 'reupload', content_md5
            except S3Error as e:
                if e.code == 'NoSuchKey':
                    self.log_progress(f"Not found: The object {file_name} not found, start to upload file.")
                    return 'not found', content_md5
            except Exception as e:
                self.handle_error(f"An unexpected check_object_exists error occurred: {str(e)}", False)
                return 'error', None
        elif self.server_type == 'bos':
            try:
                content_md5 = bos_calc_md5(file_name)
            except Exception as e:
                self.handle_error(f"An unexpected minio_calc_etag error occurred: {str(e)}", False)
                return 'error', None
            try:  # 检查文件是否已经上传
                response = self.client.get_object_meta_data(bucket_name, object_key)
                metadata = response.metadata.__dict__
                if content_md5 == metadata['content_md5'].encode('utf-8'):
                    self.log_progress(f"Uploaded: The same object {file_name} has already been uploaded.")
                    return 'uploaded', content_md5
                else:
                    self.log_progress(f'Reupload: The object {file_name} MD5 value is different.')
                    return 'reupload', content_md5
            except exception.BceError:
                self.log_progress(f"Not found: The object {file_name} not found, start to upload file.")
                return 'not found', content_md5
            except ValueError as e:
                self.handle_error(f"ValueError: {str(e)}", False)
                return 'error', None
            except Exception as e:
                self.handle_error(f"An unexpected check_object_exists error occurred: {str(e)}", False)
                return 'error', None
        else:
            self.handle_error(f'Unsupported server type {self.server_type} for object_exists.')
            return 'error', None

    def upload_object(self, bucket_name, object_key, file_name, max_retries=5):
        """
        简单上传文件到 Baidu Cloud BOS。

        :param bucket_name: BOS Bucket 的名称
        :param object_key: 上传到 BOS 的 Object 的键
        :param file_name: 本地文件的路径
        :param max_retries: 最大重试次数，默认为 5
        """
        retries = 0
        while retries < max_retries:
            try:  # 检查文件是否已经上传
                status, content_md5 = self.check_object_exists(bucket_name=bucket_name, object_key=object_key,
                                                               file_name=file_name)
                if status == 'uploaded':
                    return file_name
                elif status == 'reupload' or status == 'not found':
                    if self.server_type == 'bos':
                        with open(file_name, 'rb') as data:
                            content_length = os.path.getsize(file_name)
                            self.client.put_object(bucket_name, object_key, data, content_length, content_md5)
                        return file_name
                    elif self.server_type == 'minio':
                        with open(file_name, 'rb') as data:
                            content_length = os.path.getsize(file_name)
                            self.client.put_object(bucket_name, object_key, data, content_length)
                        return file_name
                    else:
                        self.handle_error(f"Unsupported server type {self.server_type} for upload_object.")
                        return None
                else:
                    self.handle_error(f"An unexpected {status} status occurred in upload_object.", False)
                    return None
            except Exception as e:
                self.handle_error(f"Failed to upload object {file_name}: {str(e)}", False)
                retries += 1
                if retries >= max_retries:
                    return None


    def upload_object_multi(self, bucket_name, object_key, file_name):
        try:
            if isinstance(file_name, str) and isinstance(object_key, str):
                self.upload_object(bucket_name, object_key, file_name)
            elif isinstance(file_name, list) and isinstance(object_key, list):
                if len(file_name) != len(object_key):
                    raise ValueError("If file_name and object_key are lists, they must have the same length")
                futures = []
                with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                    for cur_object_key, cur_file_name in zip(object_key, file_name):
                        future = executor.submit(self.upload_object, bucket_name, cur_object_key, cur_file_name)
                        futures.append(future)
                # Wait for all futures to complete
                concurrent.futures.wait(futures)
        except Exception as e:
            self.handle_error(f"Error in upload_object_multi: {str(e)}")

    def initiate_multipart_upload(self, bucket_name, object_key):
        if self.server_type != 'bos':
            self.handle_error(f"Unsupported server type {self.server_type} for initiate_multipart_upload.")
        try:
            response = self.client.initiate_multipart_upload(bucket_name, object_key)
            upload_id = response.upload_id
            return upload_id
        except Exception as e:
            self.handle_error(f"Failed to initiate multipart upload: {str(e)}")
            return None

    def upload_part(self, bucket_name, object_key, upload_id, part_number, part_size, file_name, offset):
        if self.server_type != 'bos':
            self.handle_error(f"Unsupported server type {self.server_type} for upload_part.")
        try:
            # Check if file exists
            if not os.path.isfile(file_name):
                raise FileNotFoundError(f"File not found: {file_name}")
            # Check if part_number is within the valid range
            if not (1 <= part_number <= 10000):
                raise ValueError("Part number must be between 1 and 10000")
            # Check if part_size is greater than 0
            if part_size <= 0:
                raise ValueError("Part size must be greater than 0")
            # Check if offset is non-negative
            if offset < 0:
                raise ValueError("Offset must be non-negative")

            # Upload part
            response = self.client.upload_part_from_file(
                bucket_name, object_key, upload_id, part_number, part_size, file_name, offset)
            return {'partNumber': part_number, 'eTag': response.metadata.etag}
        except Exception as e:
            self.handle_error(f"Failed to upload part {part_number}: {str(e)}")
            return None

    def upload_file_multipart(self, bucket_name, object_key, file_name):
        if self.server_type != 'bos':
            self.handle_error(f"Unsupported server type {self.server_type} for upload_file_multipart.")
        try:
            # Initialize multipart upload
            upload_id = self.initiate_multipart_upload(bucket_name, object_key)
            # Set initial values
            part_size = 5 * 1024 * 1024
            left_size = os.path.getsize(file_name)
            part_number = 1
            offset = 0
            part_list = []
            while left_size > 0:
                if left_size < part_size:
                    part_size = left_size
                # Upload part
                part_info = self.upload_part(bucket_name, object_key, upload_id, part_number, part_size,
                                             file_name, offset)
                # Break if no more parts to upload
                if part_info is None:
                    break
                # Update left_size, offset and part_number for the next iteration
                left_size -= part_size
                offset += part_size
                part_number += 1
                # Append part information to the list
                part_list.append(part_info)
            # Complete multipart upload
            self.complete_multipart_upload(bucket_name, object_key, upload_id, part_list)

        except Exception as e:
            self.handle_error(f"Failed to upload file {file_name} multipart: {str(e)}")

    def complete_multipart_upload(self, bucket_name, object_key, upload_id, part_list):
        if self.server_type != 'bos':
            self.handle_error(f"Unsupported server type {self.server_type} for complete_multipart_upload.")
        try:
            # Ensure part_list is not empty
            if not part_list:
                return None

            # Complete multipart upload
            response = self.client.complete_multipart_upload(
                bucket_name, object_key, upload_id, part_list)

            self.log_progress(f"Multipart upload completed for {object_key}")

            return response

        except Exception as e:
            self.handle_error(f"Failed to complete multipart upload: {str(e)}")
            return None
