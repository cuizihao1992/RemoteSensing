import os
import logging
import platform
import time
import re
from osgeo import gdal, osr
import concurrent.futures
from abc import ABC, abstractmethod
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_remove_file, is_file_in_use, safe_make_dir


class BaseConverter(BaseLogger, ABC):
    def __init__(self, input_data_list, output_data_list, tile_size=256, max_workers=16, log_filename=None,
                 enable_logging=True, log_level=logging.INFO):
        self.input_data_list = input_data_list
        self.output_data_list = output_data_list
        self.max_workers = max_workers
        self.tile_size = tile_size
        super(BaseConverter, self).__init__(log_filename, enable_logging, log_level)

    def fetch_tif_band_count(self, input_tiff_path):
        dataset = gdal.Open(input_tiff_path, gdal.GA_ReadOnly)
        if not dataset:
            self.handle_error(f'Unable to open file: {input_tiff_path}', False)
            return None
        # Get the number of bands
        band_count = dataset.RasterCount
        return band_count

    def split_multiband_tiff(self, input_tiff_path, output_dir=None):
        # Open the multiband TIF file in read-only mode
        filename, _ = os.path.splitext(os.path.basename(input_tiff_path))
        dataset = gdal.Open(input_tiff_path, gdal.GA_ReadOnly)
        if not dataset:
            self.handle_error(f'Unable to open file: {input_tiff_path}', False)
            return None
        if output_dir is None:
            return None
        # Ensure the output directory exists
        if not os.path.exists(output_dir):
            safe_make_dir(output_dir)
        # fetch a single band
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
            band_name = f'B{band}'
            output_tiff_path = os.path.join(output_dir, f'{filename}_{band_name}.tif')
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


    @staticmethod
    def warp_dataset(dataset, dst_wkt, resampling=0):
        resampling_model = [gdal.GRA_NearestNeighbour, gdal.GRA_Bilinear, gdal.GRA_Cubic]
        resample_alg = resampling_model[resampling]
        return gdal.AutoCreateWarpedVRT(dataset, None, dst_wkt, resample_alg)

    def get_tif_dataset(self, input_file, srid=None):
        retries = 0
        dataset = None
        while retries <= 5:
            dataset = gdal.Open(input_file, gdal.GA_ReadOnly)
            if dataset is None:
                time.sleep(5)
                retries += 1
            else:
                break
        if dataset is None:
            self.handle_error(f"Unable to open file: {input_file}", False)
            return None
        file_srs = osr.SpatialReference()
        file_srs.ImportFromWkt(dataset.GetProjection())
        if srid is None:
            return dataset
        else:
            out_srs = osr.SpatialReference()
            out_srs.ImportFromEPSG(srid)
            if file_srs.IsSame(out_srs):
                return dataset
            else:
                return self.warp_dataset(dataset, out_srs.ExportToWkt(), 0)

    def convert_to_cog(self, input_file, output_file, tile_size):
        dataset = None
        rm_overview_tif_path = None
        try:  # 计算金字塔缩放后的图像层级，以确保宽度或高度大于或等于切片宽度（高度）
            if os.path.isdir(output_file):
                output_file = os.path.join(output_file, os.path.basename(input_file))
            dataset = self.get_tif_dataset(input_file)
            if dataset is None:
                return None
            image_width, image_height = dataset.RasterXSize, dataset.RasterYSize
            max_level = int(min(image_width, image_height) / tile_size)
            # 确保max_level为偶数
            max_level = max_level - 1 if max_level % 2 != 0 else max_level
            # 计算2倍下采样的层级 e.g. 2,4,8,16
            level = 2
            level_list = []
            while level < max_level + 1:
                level_list.append(level)
                level *= 2
            driver = gdal.GetDriverByName('GTiff')
            num_overviews = dataset.GetRasterBand(1).GetOverviewCount()
            # 如果源文件已有overview，则生成一张移除overviews的临时tif。
            if num_overviews > 0:
                if platform.system() == 'Windows':
                    rm_overview_tif_path = output_file.replace('.tiff', '_tmp.tif')
                else:
                    rm_overview_tif_path = output_file.replace('.tif', '_tmp.tif')
                out_datasets = driver.CreateCopy(rm_overview_tif_path, dataset, options=["COPY_SRC_OVERVIEWS=NO"])
                if out_datasets is not None:
                    out_datasets.FlushCache()
                if is_file_in_use(rm_overview_tif_path):
                    self.handle_error(f"File in use, Cannot create: {rm_overview_tif_path}", False)
                    return None
                overview_removed_datasets = self.get_tif_dataset(rm_overview_tif_path)
                if overview_removed_datasets is None:
                    return None
                overview_removed_datasets.BuildOverviews("NEAREST", level_list)
                # 设置创建图像的选项
                image_creation_options = ["COPY_SRC_OVERVIEWS=YES", "TILED=YES", "INTERLEAVE=BAND",
                                          f"BLOCKXSIZE={tile_size}", f"BLOCKYSIZE={tile_size}"]
                # 可以加上“COMPRESS=DEFLATE/LZW”来对图像进行压缩
                try:
                    out_datasets = driver.CreateCopy(output_file, overview_removed_datasets, options=image_creation_options)
                    if out_datasets is not None:
                        out_datasets.FlushCache()
                except FileExistsError:
                    self.log_warning(f"File already exists: {output_file}")
            else:  # 直接生成不带overview的图像
                dataset.BuildOverviews("NEAREST", level_list)
                # 设置创建图像的选项
                image_creation_options = ["COPY_SRC_OVERVIEWS=YES", "TILED=YES", "INTERLEAVE=BAND",
                                          f"BLOCKXSIZE={tile_size}", f"BLOCKYSIZE={tile_size}"]
                # 可以加上“COMPRESS=DEFLATE/LZW”来对图像进行压缩
                out_datasets = driver.CreateCopy(output_file, dataset, options=image_creation_options)
                if out_datasets is not None:
                    out_datasets.FlushCache()
            out_datasets = None
            if is_file_in_use(output_file):
                self.handle_error(f"File in use, Cannot create: {output_file}", False)
            return 'success'
        except KeyboardInterrupt:
            self.log_progress("KeyboardInterrupt: Cleaning up...")
            if os.path.exists(output_file):
                safe_remove_file(output_file)
            raise
        except Exception as e:
            self.handle_error(f"Conversion error: {str(e)}, Problem files: {input_file}", False)
        finally:
            if dataset:
                del dataset

    def convert_to_cog_multi(self):
        try:
            # Set to store unique directory paths
            unique_dirs = set()
            # Iterate through each output path, extract directory, and add to the set
            for output_path in self.output_data_list:
                dir_path = os.path.dirname(output_path)
                unique_dirs.add(dir_path)
            # Iterate through unique directories and create if they don't exist
            for unique_dir in unique_dirs:
                if not os.path.exists(unique_dir):
                    safe_make_dir(unique_dir)
                    self.log_progress(f"Created directory: {unique_dir}")
            with concurrent.futures.ProcessPoolExecutor(max_workers=self.max_workers) as executor:
                futures = []
                for input_file, output_file in zip(self.input_data_list, self.output_data_list):
                    future = executor.submit(self.convert_to_cog, input_file, output_file, self.tile_size)
                    futures.append(future)
                # Wait for all futures to complete
                concurrent.futures.wait(futures)
        except Exception as e:
            self.handle_error(f"Error in convert_to_cog_multi: {str(e)}")

    @abstractmethod
    def run_conversion(self):
        pass
