import json

from SatelliteDataUtils.BaseDataPipeline import BaseDataPipeline
from SatelliteDataUtils.Downloader.ModisDataDownloader import ModisDataDownloader
from SatelliteDataUtils.Converter.ModisConverter import ModisConverter
from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_make_dir
from SatelliteDataUtils.MetadataImporter.ModisMetadataImporter import ModisMetadataImporter
from SatelliteDataUtils.RasterDataImporter.ModisRasterDataImporter import ModisRasterDataImporter
import os
import yaml
import logging
import argparse


def load_config(file_path="config.yml", encoding="utf-8"):
    with open(file_path, 'r', encoding=encoding) as config_file:
        return yaml.safe_load(config_file)


class ModisDataPipeline(BaseDataPipeline):
    def __init__(self,
                 # 日志参数
                 log_filename='Modis.log', enable_logging=True, log_level=logging.INFO,
                 # 下载参数
                 usgs_username='', usgs_password='',
                 nasa_username='', nasa_password='',
                 download_path="./modis", download_max_worker=5,
                 proxies=None, check_filename=True, enable_processbar=True,
                 # 切片参数
                 convert_input_data='./modis', convert_output_data='./modis_cog',
                 tile_size=256, scene_based=True, convert_max_worker=16,
                 # 元数据上传参数(postgresql)
                 metadata_input='', default_band=None,
                 db_host='YOUR_DB_HOST', db_port=3306, db_user='YOUR_DB_USER', db_password='YOUR_DB_PASSWORD', db_name='YOUR_DB_NAME',
                 # 上传对象存储服务器参数
                 server_type='bos',
                 server_host='bj.bcebos.com', access_key_id='YOUR_ACCESS_KEY_ID',
                 secret_access_key='YOUR_SECRET_ACCESS_KEY', upload_max_worker=16,
                 # 附加参数
                 clear_origin_temp_files=False, clear_cog_temp_files=False,
                 is_update_product_info=True, base_downloaded_scene=False, base_downloaded_path=None,
                 # 预搜索数据集参数，用于寻找数据集
                 catalog=None, category_id=None, dataset_name="modis_mod13q1_v61",
                 tmp_filter_start_date="2022-01-01", tmp_filter_end_date="2022-05-30",
                 spatial_filter_type='mbr',
                 spatial_filter_bbox=None,
                 spatial_filter_geojson=None,
                 sort_direction='asc', sort_field='',
                 # 景搜索参数，查找符合条件的景
                 filename_filter=r'',  # 使用正则过滤文件，接口不支持文件名的过滤
                 start_date='2024-01-01', end_date='2024-01-02',  # 采集时间过滤 Acquisition Filter
                 cloud_min=None, cloud_max=None, unknown_cloud=True,  # 云量范围过滤 CloudCover Filter
                 filter_type=None, bbox=None, geojson=None,  # 空间过滤 spatial Filter
                 scene_sort_field=None,
                 scene_sort_direction=None,
                 starting_number=0,
                 max_results=5,
                 # 是否使用yaml读取
                 yaml_config=None):
        if yaml_config is None:
            super(ModisDataPipeline, self).__init__(log_filename=log_filename, enable_logging=enable_logging,
                                                    log_level=log_level, is_update_product_info=is_update_product_info,
                                                    clear_origin_temp_files=clear_origin_temp_files,
                                                    clear_cog_temp_files=clear_cog_temp_files,
                                                    base_downloaded_scene=base_downloaded_scene,
                                                    base_downloaded_path=base_downloaded_path)
            self.log_progress(f'Use command line parameters to initialize ModisDataPipeline.')
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                self.downloader = ModisDataDownloader(filename_filter=filename_filter,
                                                      usgs_username=usgs_username, usgs_password=usgs_password,
                                                      nasa_username=nasa_username, nasa_password=nasa_password,
                                                      download_path=download_path,
                                                      max_workers=download_max_worker,
                                                      proxies=proxies,
                                                      check_filename=check_filename,
                                                      enable_processbar=enable_processbar,
                                                      enable_logging=enable_logging,
                                                      log_filename=log_filename,
                                                      log_level=log_level
                                                      )
            self.converter = ModisConverter(input_data=convert_input_data,
                                            output_data=convert_output_data,
                                            tile_size=tile_size,
                                            scene_based=scene_based,
                                            max_workers=convert_max_worker,
                                            enable_logging=enable_logging,
                                            log_filename=log_filename,
                                            log_level=log_level)
            self.metadata_importer = ModisMetadataImporter(metadata_input=metadata_input,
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
            self.raster_data_importer = ModisRasterDataImporter(server_type=server_type,
                                                                server_host=server_host,
                                                                access_key_id=access_key_id,
                                                                secret_access_key=secret_access_key,
                                                                max_workers=upload_max_worker,
                                                                enable_logging=enable_logging,
                                                                log_filename=log_filename,
                                                                log_level=log_level)
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                self.downloader.search_dataset(catalog=catalog,
                                               category_id=category_id,
                                               dataset_name=dataset_name,
                                               start_date=tmp_filter_start_date,
                                               end_date=tmp_filter_end_date,
                                               spatial_filter_type=spatial_filter_type,
                                               bbox=spatial_filter_bbox,
                                               geojson=spatial_filter_geojson,
                                               sort_direction=sort_direction,
                                               sort_field=sort_field
                                               )
                self.downloader.search_scene(start_date=start_date, end_date=end_date,
                                             spatial_filter_type=filter_type, bbox=bbox, geojson=geojson,
                                             cloud_min=cloud_min, cloud_max=cloud_max, unknown_cloud=unknown_cloud,
                                             sort_field=scene_sort_field,
                                             sort_direction=scene_sort_direction,
                                             starting_number=starting_number,
                                             max_results=max_results)
            self.default_band = default_band
        else:
            utils = yaml_config.get('utils')
            log_config = yaml_config.get('log')
            download_config = yaml_config.get('download_module')
            convert_config = yaml_config.get('convert_module')
            postgresql = yaml_config.get('postgresql')
            metadata_config = yaml_config.get('metadata_module')
            upload_config = yaml_config.get('upload_module')
            search_dataset_config = yaml_config.get('search_dataset')
            search_scene_config = yaml_config.get('search_scene')
            super(ModisDataPipeline, self).__init__(
                log_filename=log_config.get('log_filename'),
                enable_logging=log_config.get('enable_logging'),
                log_level=getattr(logging, log_config.get('log_level', 'info').upper()),
                is_update_product_info=utils.get('is_update_product_info'),
                clear_origin_temp_files=utils.get('clear_origin_temp_files'),
                clear_cog_temp_files=utils.get('clear_cog_temp_files'),
                base_downloaded_scene=utils.get('base_downloaded_scene'),
                base_downloaded_path=utils.get('base_downloaded_path')
            )
            self.log_progress(f'Use YAML configuration to initialize ModisDataPipeline.')
            self.default_band = utils.get('default_band')
            if not (self.base_downloaded_scene and self.base_downloaded_path is not None):
                self.downloader = ModisDataDownloader(
                    usgs_username=download_config.get('usgs_username'),
                    usgs_password=download_config.get('usgs_password'),
                    nasa_username=download_config.get('nasa_username'),
                    nasa_password=download_config.get('nasa_password'),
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
            self.converter = ModisConverter(
                input_data=convert_config.get('convert_input_data'),
                output_data=convert_config.get('convert_output_data'),
                tile_size=convert_config.get('tile_size'),
                scene_based=convert_config.get('scene_based'),
                max_workers=convert_config.get('convert_max_worker'),
                log_filename=log_config.get('log_filename'),
                enable_logging=log_config.get('enable_logging'),
                log_level=getattr(logging, log_config.get('log_level', 'info').upper())
            )
            self.metadata_importer = ModisMetadataImporter(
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
            self.raster_data_importer = ModisRasterDataImporter(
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
                self.downloader.search_dataset(
                    dataset_name=search_dataset_config.get('dataset_name'),
                    start_date=search_dataset_config.get('start_date'),
                    end_date=search_dataset_config.get('end_date'),
                    spatial_filter_type=search_dataset_config.get('spatial_filter_type'),
                    bbox=search_dataset_config.get('bbox'),
                    sort_field=search_dataset_config.get('sort_field'),
                    sort_direction=search_dataset_config.get('sort_direction')
                )
                self.downloader.search_scene(
                    start_date=search_scene_config.get('start_date'),
                    end_date=search_scene_config.get('end_date'),
                    spatial_filter_type=search_scene_config.get('spatial_filter_type'),
                    bbox=search_scene_config.get('bbox'),
                    cloud_min=search_scene_config.get('cloud_min'),
                    cloud_max=search_scene_config.get('cloud_max'),
                    unknown_cloud=search_scene_config.get('unknown_cloud'),
                    sort_field=search_scene_config.get('sort_field'),
                    sort_direction=search_scene_config.get('sort_direction'),
                    starting_number=search_scene_config.get('starting_number'),
                    max_results=search_scene_config.get('max_results')
                )
        # 初始化目录
        if not os.path.exists(self.downloader.download_path):
            safe_make_dir(self.downloader.download_path)
        if not os.path.exists(self.converter.convert_output_data):
            safe_make_dir(self.converter.convert_output_data)

    def grep_metadata_scene_path(self, dirname):
        return os.path.join(self.converter.convert_output_data, dirname)

    def data_pipeline(self, **kwargs):
        return super().data_pipeline('Modis')


if __name__ == "__main__":
    # pycharm等IDE使用进度条终端出现反复刷新行的问题，
    # 请点击Run -> Edit configurations -> Emulate terminal in output console 打勾 -> apply
    # proxy = {
    #     "http": r"http://127.0.0.1:7890",
    #     "https": r"http://127.0.0.1:7890"
    # }
    # proxy = None

    parser = argparse.ArgumentParser(description="Modis Data Pipeline Command Line Tool")

    # 添加命令行参数
    parser.add_argument("--log-filename", default='Modis.log', help="日志文件名")
    parser.add_argument("--enable-logging", default=True, type=bool, help="是否启用日志记录")
    parser.add_argument("--log-level", default='INFO', help="日志级别")

    # 下载参数
    parser.add_argument("--usgs_username", default='', help="用户名")
    parser.add_argument("--usgs_password", default='', help="密码")
    parser.add_argument("--download-path", default="./modis", help="下载路径")
    parser.add_argument("--download-max-worker", default=5, type=int, help="下载最大工作线程数")
    parser.add_argument("--proxies", default=None, help="代理配置")
    parser.add_argument("--check-filename", default=True, type=bool, help="是否跳过已经导入的景")
    parser.add_argument("--enable-processbar", default=True, type=bool, help="是否启用进度条")

    # 切片参数
    parser.add_argument("--convert-input-data", default='./modis', help="切片输入数据路径,"
                                                                        "同一数据流下设置与下载路径相同")
    parser.add_argument("--convert-output-data", default='./modis_cog', help="切片输出数据路径")
    parser.add_argument("--tile-size", default=256, type=int, help="切片采样步长")
    parser.add_argument("--scene-based", default=True, type=bool, help="基于下载解压场景文件为单位的处理")
    parser.add_argument("--convert-max-worker", default=16, type=int, help="最大切片工作进程数")

    # 元数据上传参数(postgresql)
    parser.add_argument("--metadata-input", default='', help="元数据输入, 使用整个数据流的下载会自动生成不必设置")
    parser.add_argument("--db-host", default='120.48.44.57', help="数据库主机")
    parser.add_argument("--db-port", default=3306, type=int, help="数据库端口")
    parser.add_argument("--db-user", default='oge', help="数据库用户名")
    parser.add_argument("--db-usgs_password", default='ypfamily608', help="数据库密码")
    parser.add_argument("--db-name", default='oge', help="数据库名")

    # 上传对象存储服务器参数
    parser.add_argument("--server-type", default='bos', help="对象服务器类型")
    parser.add_argument("--server-host", default='bj.bcebos.com', help="对象服务器 主机域名")
            parser.add_argument("--access-key-id", default='YOUR_ACCESS_KEY_ID', help="BOS访问密钥ID")
            parser.add_argument("--secret-access-key", default='YOUR_SECRET_ACCESS_KEY', help="BOS访问密钥")
    parser.add_argument("--upload-max-worker", default=16, type=int, help="上传最大工作线程数")

    # 附加参数
    parser.add_argument("--default-band", default=None, help="默认波段，用于元数据获取和缩略图生成")
    parser.add_argument("--clear-origin-temp-files", default=False, type=bool, help="清除下载临时文件")
    parser.add_argument("--clear-cog-temp-files", default=False, type=bool, help="清除切片临时文件")
    parser.add_argument("--is-update-product-info", default=True, type=bool, help="是否更新产品信息")
    parser.add_argument("--base-downloaded-scene", default=False, type=bool, help="是否基于已有的场景批量导入")
    parser.add_argument("--base-downloaded-path", default=None, help="已有场景批量导入路径")

    # 预搜索数据集参数，用于寻找数据集
    parser.add_argument("--catalog", default=None, help="目录,用于识别与给定应用程序关联的数据集")
    parser.add_argument("--category-id", default=None, help="分类 ID")
    parser.add_argument("--dataset-name", default="modis_mod13q1_v61", help="数据集名称")
    parser.add_argument("--tmp-filter-start-date", default="2022-01-01", help="临时过滤开始日期")
    parser.add_argument("--tmp-filter-end-date", default="2022-05-30", help="临时过滤结束日期")
    parser.add_argument("--spatial-filter-type", default=None, help="空间过滤类型,输入mbr/geojson")
    parser.add_argument("--spatial-filter-bbox", default=None, help="type为mbr有效,空间过滤边界框,"
                                                                    "输入python列表串,分别表示西南 东北角点 纬度经度,"
                                                                    "如[-90,-180,90,180]")
    parser.add_argument("--spatial-filter-geojson", default=None, help="type为geojson有效,"
                                                                       "给出geojson文件路径读取")
    parser.add_argument("--sort-direction", default='asc', help="数据集排序方向")
    parser.add_argument("--sort-field", default='', help="数据集排序字段")

    # 景搜索参数，查找符合条件的景
    parser.add_argument("--filename-filter", default=r'LC08|LT08', help="景名正则过滤")
    parser.add_argument("--start-date", default='2024-01-01', help="景开始日期")
    parser.add_argument("--end-date", default='2024-01-02', help="景结束日期")
    parser.add_argument("--cloud-min", default=None, help="景云量最小值")
    parser.add_argument("--cloud-max", default=None, help="景云量最大值")
    parser.add_argument("--unknown-cloud", default=True, type=bool, help="包含未知云量")
    parser.add_argument("--filter-type", default=None, help="景过滤类型,输入mbr/geojson")
    parser.add_argument("--bbox", default=None, help="type为mbr有效,空间过滤边界框,"
                                                     "输入python列表串,分别表示西南 东北角点 纬度经度,"
                                                     "如[-90,-180,90,180]")
    parser.add_argument("--geojson", default=None, help="type为geojson有效,"
                                                        "给出geojson文件路径读取")
    parser.add_argument("--scene-sort-field", default=None, help="景排序字段")
    parser.add_argument("--scene-sort-direction", default=None, help="景排序方向")
    parser.add_argument("--starting-number", default=0, type=int, help="起始序号")
    parser.add_argument("--max-results", default=5, type=int, help="最大结果数")

    # 是否使用yaml读取
    parser.add_argument("--yaml-config", default=False, type=str, help="是否使用YAML 配置, 输入文件路径")

    args = parser.parse_args()


    def load_json_to_dict(file_path):
        try:
            with open(file_path, 'r') as file:
                data = json.load(file)
            return data
        except FileNotFoundError:
            print(f"Error: File '{file_path}' not found.")
            return None
        except json.JSONDecodeError:
            print(f"Error: Failed to decode JSON from file '{file_path}'.")
            return None


    if args.yaml_config:
        config_data = load_config(args.yaml_config)
        pipeline = ModisDataPipeline(yaml_config=config_data)
    else:
        # 使用命令行参数初始化 ModisDataPipeline 对象
        pipeline = ModisDataPipeline(
            # 日志参数
            log_filename=args.log_filename,
            enable_logging=args.enable_logging,
            log_level=args.log_level,
            # 下载参数
            usgs_username=args.usgs_username,
            usgs_password=args.usgs_password,
            download_path=args.download_path,
            download_max_worker=args.download_max_worker,
            proxies=args.proxies,
            check_filename=args.check_filename,
            enable_processbar=args.enable_processbar,
            # 切片参数
            convert_input_data=args.convert_input_data,
            convert_output_data=args.convert_output_data,
            tile_size=args.tile_size,
            scene_based=args.scene_based,
            convert_max_worker=args.convert_max_worker,
            # 元数据上传参数(postgresql)
            metadata_input=args.metadata_input,
            default_band=args.default_band,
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
            is_update_product_info=args.is_is_update_product_info,
            base_downloaded_scene=args.base_downloaded_scene,
            base_downloaded_path=args.base_downloaded_path,
            # 预搜索数据集参数，用于寻找数据集
            catalog=args.catalog,
            category_id=args.category_id,
            dataset_name=args.dataset_name,
            tmp_filter_start_date=args.tmp_filter_start_date,
            tmp_filter_end_date=args.tmp_filter_end_date,
            spatial_filter_type=args.spatial_filter_type,
            spatial_filter_bbox=args.spatial_filter_bbox,
            spatial_filter_geojson=load_json_to_dict(args.spatial_filter_geojson)
            if args.spatial_filter_geojson else None,
            sort_direction=args.sort_direction,
            sort_field=args.sort_field,
            # 景搜索参数，查找符合条件的景
            filename_filter=args.filename_filter,
            start_date=args.start_date,
            end_date=args.end_date,
            cloud_min=args.cloud_min,
            cloud_max=args.cloud_max,
            unknown_cloud=args.unknown_cloud,
            filter_type=args.filter_type,
            bbox=args.bbox,
            geojson=load_json_to_dict(args.geojson) if args.geojson else None,
            scene_sort_field=args.scene_sort_field,
            scene_sort_direction=args.scene_sort_direction,
            starting_number=args.starting_number,
            max_results=args.max_results
        )
    pipeline.data_pipeline()
