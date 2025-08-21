import argparse
import logging
import yaml
from SatelliteDataUtils.BaseDataPipeline import BaseDataPipeline
from SatelliteDataUtils.Downloader.SentinelDataDownloader import SentinelDataDownloader
from SatelliteDataUtils.Converter.SentinelConverter import SentinelConverter
from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_make_dir
from SatelliteDataUtils.MetadataImporter.SentinelMetadataImporter import SentinelMetadataImporter
from SatelliteDataUtils.RasterDataImporter.SentinelRasterDataImporter import SentinelRasterDataImporter
import os
import asyncio

def load_config(file_path="config.yml", encoding="utf-8"):
    with open(file_path, 'r', encoding=encoding) as config_file:
        return yaml.safe_load(config_file)


class SentinelDataPipeline(BaseDataPipeline):
    def __init__(self,
                 # 日志参数
                 log_filename='sentinel2.log', enable_logging=True, log_level=logging.INFO,
                 # 下载参数
                 excel_path=False, cache_file=False,
                 username='', password='', download_path="./sentinel2", download_max_worker=5,
                 proxies=None, check_filename=True, enable_processbar=True,
                 # 切片参数
                 convert_input_data='./sentinel2', convert_output_data='./sentinel2_cog',
                 tile_size=256, scene_based=True, convert_max_worker=16,
                 # 元数据上传参数(postgresql)
                 metadata_input='',
                 db_host='YOUR_DB_HOST', db_port=3306, db_user='YOUR_DB_USER', db_password='YOUR_DB_PASSWORD', db_name='YOUR_DB_NAME',
                 # 上传对象存储服务器参数
                 server_type='bos',
                 server_host='bj.bcebos.com', access_key_id='YOUR_ACCESS_KEY_ID',
                 secret_access_key='YOUR_SECRET_ACCESS_KEY', upload_max_worker=16,
                 # 附加参数
                 clear_origin_temp_files=False, clear_cog_temp_files=False,
                 is_update_product_info=True, base_downloaded_scene=False, base_downloaded_path=None,
                 # 景搜索参数，查找符合条件的景
                 query_name='L1C',  # 查询名称搜索关键字
                 collection='SENTINEL-2',  # 数据集名称
                 start_date='2024-01-01', end_date='2024-01-02',  # 采集时间过滤 Acquisition Filter
                 cloud_min=None, cloud_max=None,  # 云量范围过滤 CloudCover Filter
                 area_type=None, coordinates=None,  # 空间过滤 spatial Filter
                 orderby_option=None,
                 orderby_direction=None,
                 starting_number=0,
                 max_results=5,
                 count=False,
                 expand=False,
                 # 是否使用yaml读取
                 yaml_config=None):
        if yaml_config is None:
            super(SentinelDataPipeline, self).__init__(log_filename=log_filename, enable_logging=enable_logging,
                                                       log_level=log_level, is_update_product_info=is_update_product_info,
                                                       clear_origin_temp_files=clear_origin_temp_files,
                                                       clear_cog_temp_files=clear_cog_temp_files,
                                                       base_downloaded_scene=base_downloaded_scene,
                                                       base_downloaded_path=base_downloaded_path)
            self.log_progress(f'Use command line parameters to initialize SentinelDataPipeline.')
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                self.downloader = SentinelDataDownloader(username=username, password=password,
                                                         download_path=download_path,
                                                         max_workers=download_max_worker,
                                                         proxies=proxies,
                                                         check_filename=check_filename,
                                                         enable_logging=enable_logging,
                                                         log_filename=log_filename,
                                                         log_level=log_level,
                                                         enable_processbar=enable_processbar
                                                         )
            self.converter = SentinelConverter(convert_input=convert_input_data,
                                               convert_output=convert_output_data,
                                               tile_size=tile_size,
                                               process_dir_based=scene_based,
                                               max_workers=convert_max_worker,
                                               enable_logging=enable_logging,
                                               log_filename=log_filename,
                                               log_level=log_level)
            self.metadata_importer = SentinelMetadataImporter(metadata_input=metadata_input,
                                                              db_host=db_host,
                                                              db_port=db_port,
                                                              db_user=db_user,
                                                              db_password=db_password,
                                                              db_name=db_name,
                                                              enable_logging=enable_logging,
                                                              log_filename=log_filename,
                                                              log_level=log_level)
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                # 传递已有的数据库连接对象
                self.downloader.conn = self.metadata_importer.conn
            self.raster_data_importer = SentinelRasterDataImporter(server_type=server_type,
                                                                   server_host=server_host,
                                                                   access_key_id=access_key_id,
                                                                   secret_access_key=secret_access_key,
                                                                   max_workers=upload_max_worker,
                                                                   enable_logging=enable_logging,
                                                                   log_filename=log_filename,
                                                                   log_level=log_level)
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                if excel_path:
                    self.downloader.download_from_excel(
                        excel_path=excel_path,
                        cache_file=cache_file,
                        query_name=query_name,
                        start_date=start_date, end_date=end_date,
                        collection=collection,
                        area_type=area_type, coordinates=coordinates,
                        cloud_min=cloud_min, cloud_max=cloud_max,
                        orderby_option=orderby_option,
                        orderby_direction=orderby_direction,
                        starting_number=starting_number,
                        max_results=max_results,
                        count=count
                    )
                else:
                    self.downloader.search_scene(query_name=query_name,
                                                 start_date=start_date, end_date=end_date,
                                                 collection=collection,
                                                 area_type=area_type, coordinates=coordinates,
                                                 cloud_min=cloud_min, cloud_max=cloud_max,
                                                 orderby_option=orderby_option,
                                                 orderby_direction=orderby_direction,
                                                 starting_number=starting_number,
                                                 max_results=max_results,
                                                 count=count,
                                                 expand=expand
                                                 )
        else:
            utils = yaml_config.get('utils')
            log_config = yaml_config.get('log')
            download_config = yaml_config.get('download_module')
            convert_config = yaml_config.get('convert_module')
            postgresql = yaml_config.get('postgresql')
            metadata_config = yaml_config.get('metadata_module')
            upload_config = yaml_config.get('upload_module')
            search_scene_config = yaml_config.get('search_scene')
            super(SentinelDataPipeline, self).__init__(
                log_filename=log_config.get('log_filename'),
                enable_logging=log_config.get('enable_logging'),
                log_level=getattr(logging, log_config.get('log_level', 'info').upper()),
                is_update_product_info=utils.get('is_update_product_info'),
                clear_origin_temp_files=utils.get('clear_origin_temp_files'),
                clear_cog_temp_files=utils.get('clear_cog_temp_files'),
                base_downloaded_scene=utils.get('base_downloaded_scene'),
                base_downloaded_path=utils.get('base_downloaded_path')
            )
            self.log_progress(f'Use YAML configuration to initialize SentinelDataPipeline.')
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                self.downloader = SentinelDataDownloader(
                    username=download_config.get('username'),
                    password=download_config.get('password'),
                    download_path=download_config.get('download_path'),
                    filename_filter=utils.get('filename_filter'),
                    enable_logging=log_config.get('enable_logging'),
                    log_filename=log_config.get('log_filename'),
                    log_level=getattr(logging, log_config.get('log_level', 'info').upper()),
                    max_workers=download_config.get('download_max_worker'),
                    proxies=download_config.get('proxies'),
                    check_filename=download_config.get('check_filename'),
                    enable_processbar=download_config.get('enable_processbar')
                )
            self.converter = SentinelConverter(
                convert_input=convert_config.get('convert_input_data'),
                convert_output=convert_config.get('convert_output_data'),
                tile_size=convert_config.get('tile_size'),
                process_dir_based=convert_config.get('scene_based'),
                max_workers=convert_config.get('convert_max_worker'),
                log_filename=log_config.get('log_filename'),
                enable_logging=log_config.get('enable_logging'),
                log_level=getattr(logging, log_config.get('log_level', 'info').upper())
            )
            self.metadata_importer = SentinelMetadataImporter(
                metadata_input=metadata_config.get('metadata_input'),
                db_host=postgresql.get('db_host'),
                db_port=postgresql.get('db_port'),
                db_user=postgresql.get('db_user'),
                db_password=postgresql.get('db_password'),
                db_name=postgresql.get('db_name'),
                log_filename=log_config.get('log_filename'),
                enable_logging=log_config.get('enable_logging'),
                log_level=getattr(logging, log_config.get('log_level', 'info').upper())
            )
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                # 传递已有的数据库连接对象
                self.downloader.conn = self.metadata_importer.conn
            self.raster_data_importer = SentinelRasterDataImporter(
                server_type=upload_config.get('server_type'),
                server_host=upload_config.get('server_host'),
                access_key_id=upload_config.get('access_key_id'),
                secret_access_key=upload_config.get('secret_access_key'),
                max_workers=upload_config.get('upload_max_worker'),
                log_filename=log_config.get('log_filename'),
                enable_logging=log_config.get('enable_logging'),
                log_level=getattr(logging, log_config.get('log_level', 'info').upper())
            )
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                if search_scene_config.get('excel_path'):
                    self.downloader.download_from_excel(
                        excel_path=search_scene_config.get('excel_path'),
                        cache_file=search_scene_config.get('cache_file'),
                        query_name=search_scene_config.get('query_name'),
                        start_date=search_scene_config.get('start_date'),
                        end_date=search_scene_config.get('end_date'),
                        collection=search_scene_config.get('collection'),
                        area_type=search_scene_config.get('area_type'),
                        coordinates=search_scene_config.get('coordinates'),
                        cloud_min=search_scene_config.get('cloud_min'),
                        cloud_max=search_scene_config.get('cloud_max'),
                        orderby_option=search_scene_config.get('orderby_option'),
                        orderby_direction=search_scene_config.get('orderby_direction'),
                        starting_number=search_scene_config.get('starting_number'),
                        max_results=search_scene_config.get('max_results'),
                        count=search_scene_config.get('count')
                    )
                else:
                    self.downloader.search_scene(
                        start_date=search_scene_config.get('start_date'),
                        end_date=search_scene_config.get('end_date'),
                        query_name=search_scene_config.get('query_name'),
                        collection=search_scene_config.get('collection'),
                        area_type=search_scene_config.get('area_type'),
                        coordinates=search_scene_config.get('coordinates'),
                        cloud_min=search_scene_config.get('cloud_min'),
                        cloud_max=search_scene_config.get('cloud_max'),
                        orderby_option=search_scene_config.get('orderby_option'),
                        orderby_direction=search_scene_config.get('orderby_direction'),
                        starting_number=search_scene_config.get('starting_number'),
                        max_results=search_scene_config.get('max_results'),
                        count=search_scene_config.get('count'),
                        expand=search_scene_config.get('expand')
                    )
        # 初始化目录
        # if not os.path.exists(self.downloader.download_path):
        #     safe_make_dir(self.downloader.download_path)

        if not os.path.exists(self.converter.convert_output_data):
            safe_make_dir(self.converter.convert_output_data)




    def grep_metadata_scene_path(self, dirname):
        return os.path.join(self.converter.convert_output_data, dirname)

    def data_pipeline(self, **kwargs):
        return super().data_pipeline('Sentinel')


if __name__ == "__main__":

    # pycharm等IDE使用进度条终端出现反复刷新行的问题，请点击Run -> Edit configurations -> Emulate terminal in output console 打勾 -> apply
    parser = argparse.ArgumentParser(description="Sentinel Data Pipeline Command Line Tool")

    # 添加命令行参数
    parser.add_argument("--log-filename", default='sentinel2.log', help="日志文件名")
    parser.add_argument("--enable-logging", default=True, type=bool, help="是否启用日志记录")
    parser.add_argument("--log-level", default='INFO', help="日志级别")

    # 下载参数
    parser.add_argument("--excel-path", default=None, help="Excel文件路径")
    parser.add_argument("--cache-file", default=False, type=bool, help="是否缓存景下载相关信息")
    parser.add_argument("--username", default='', help="用户名")
    parser.add_argument("--password", default='', help="密码")
    parser.add_argument("--download-path", default="./sentinel2", help="下载路径")
    parser.add_argument("--download-max-worker", default=5, type=int, help="下载最大工作线程数")
    parser.add_argument("--proxies", default=None, help="代理配置")
    parser.add_argument("--check-filename", default=True, type=bool, help="是否跳过已经导入的景")
    parser.add_argument("--enable-processbar", default=True, type=bool, help="是否启用进度条")

    # 切片参数
    parser.add_argument("--convert-input-data", default='./sentinel2', help="切片输入数据路径,"
                                                                            "同一数据流下设置与下载路径相同")
    parser.add_argument("--convert-output-data", default='./sentinel2_cog', help="切片输出数据路径")
    parser.add_argument("--tile-size", default=256, type=int, help="切片采样步长")
    parser.add_argument("--scene-based", default=True, type=bool, help="基于下载解压场景文件为单位的处理")
    parser.add_argument("--convert-max-worker", default=16, type=int, help="最大切片工作进程数")

    # 元数据上传参数(postgresql)
    parser.add_argument("--metadata-input", default='', help="元数据输入, 使用整个数据流的下载会自动生成不必设置")
    parser.add_argument("--db-host", default='120.48.44.57', help="数据库主机")
    parser.add_argument("--db-port", default=3306, type=int, help="数据库端口")
    parser.add_argument("--db-user", default='oge', help="数据库用户名")
    parser.add_argument("--db-password", default='ypfamily608', help="数据库密码")
    parser.add_argument("--db-name", default='oge', help="数据库名")

    # 上传对象存储服务器参数
    parser.add_argument("--server-type", default='bos', help="对象服务器类型")
    parser.add_argument("--server-host", default='bj.bcebos.com', help="对象服务器 主机域名")
            parser.add_argument("--access-key-id", default='YOUR_ACCESS_KEY_ID', help="BOS访问密钥ID")
            parser.add_argument("--secret-access-key", default='YOUR_SECRET_ACCESS_KEY', help="BOS访问密钥")
    parser.add_argument("--upload-max-worker", default=16, type=int, help="上传最大工作线程数")

    # 附加参数
    parser.add_argument("--clear-origin-temp-files", default=False, type=bool, help="清除下载临时文件")
    parser.add_argument("--clear-cog-temp-files", default=False, type=bool, help="清除切片临时文件")
    parser.add_argument("--is-update-product-info", default=True, type=bool, help="是否更新产品信息")
    parser.add_argument("--base-downloaded-scene", default=False, type=bool, help="是否基于已有的场景批量导入")
    parser.add_argument("--base-downloaded-path", default=None, help="已有场景批量导入路径")

    # 景搜索参数，查找符合条件的景
    parser.add_argument("--query-name", default=None, help="景名搜索关键字")
    parser.add_argument("--collection", default=None, help="数据集名称")
    parser.add_argument("--start-date", default='2024-01-01', help="景开始日期")
    parser.add_argument("--end-date", default='2024-01-02', help="景结束日期")
    parser.add_argument("--cloud-min", default=None, help="景云量最小值")
    parser.add_argument("--cloud-max", default=None, help="景云量最大值")
    parser.add_argument("--area-type", default=None, help="景地理空间过滤类型,输入point/polygon")
    parser.add_argument("--coordinate", default=None, help="type为point时输入一个经纬度元组，如(100,30);"
                                                           "type为polygon时输入一个元组的经纬度元组坐标列表，"
                                                           "如[(180,0),(0,90),(-180,0),(0,-90)]")
    parser.add_argument("--orderby-option", default=None, help="景排序字段")
    parser.add_argument("--orderby-direction", default=None, help="景排序方向")
    parser.add_argument("--starting-number", default=0, type=int, help="起始序号")
    parser.add_argument("--max-results", default=5, type=int, help="最大结果数")
    parser.add_argument('--count', default=False, type=bool, help='是否返回结果数量,启用会延缓查询速度')
    parser.add_argument('--expand', default=False, type=bool, help='展开查询结果,可选值Attributes/Assets/none,'
                                                                   'expand选项使用户能够查看每个返回结果的完整元数据')

    # 是否使用yaml读取
    parser.add_argument("--yaml-config", default=False, type=str, help="是否使用YAML 配置, 输入文件路径")

    args = parser.parse_args()

    if args.yaml_config:
        config_data = load_config(args.yaml_config)
        print(config_data)
        pipeline = SentinelDataPipeline(yaml_config=config_data)
    else:
        pipeline = SentinelDataPipeline(
            # 日志参数
            log_filename=args.log_filename,
            enable_logging=args.enable_logging,
            log_level=args.log_level,
            # 下载参数
            excel_path=args.excel_path,
            cache_file=args.cache_file,
            username=args.username,
            password=args.password,
            download_path=args.download_path,
            download_max_worker=args.download_max_worker,
            check_filename=args.check_filename,
            proxies=args.proxies,
            enable_processbar=args.enable_processbar,
            # 切片参数
            convert_input_data=args.convert_input_data,
            convert_output_data=args.convert_output_data,
            tile_size=args.tile_size,
            scene_based=args.scene_based,
            convert_max_worker=args.convert_max_worker,
            # 元数据上传参数(postgresql)
            metadata_input=args.metadata_input,
            db_host=args.db_host,
            db_port=args.db_port,
            db_user=args.db_user,
            db_password=args.db_password,
            db_name=args.db_name,
            # 上传对象存储服务器参数
            server_type=args.server_type,
            server_host=args.server_host,
            access_key_id=args.access_key_id,
            secret_access_key=args.secret_access_key,
            upload_max_worker=args.upload_max_worker,
            # 附加参数
            clear_origin_temp_files=args.clear_origin_temp_files,
            clear_cog_temp_files=args.clear_cog_temp_files,
            is_update_product_info=args.is_update_product_info,
            base_downloaded_scene=True,
            base_downloaded_path=args.base_downloaded_path,
            # 景搜索参数，查找符合条件的景
            query_name=args.query_name,
            collection=args.collection,
            start_date=args.start_date,
            end_date=args.end_date,
            cloud_min=args.cloud_min,
            cloud_max=args.cloud_max,
            area_type=args.area_type,
            coordinates=args.coordinate,
            orderby_option=args.orderby_option,
            orderby_direction=args.orderby_direction,
            starting_number=args.starting_number,
            max_results=args.max_results,
            count=args.count,
            expand=args.expand
        )
    pipeline.data_pipeline()
