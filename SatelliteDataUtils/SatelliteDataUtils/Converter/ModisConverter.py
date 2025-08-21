import logging
import os
import re
import time
from osgeo import gdal, osr

from SatelliteDataUtils.Converter.BaseConverter import BaseConverter
from SatelliteDataUtils.FileHandler.BaseFileHandler import get_file_or_dir, is_same_file_names, safe_remove_file, \
    safe_rename_file, is_same_file_dir, is_file_in_use, safe_make_dir


class convertModisGdal:
    """A class to convert modis data from hdf to GDAL formats using GDAL

       :param str hdf_name: name of input data
       :param str prefix: prefix for output data
       :param list subset: the subset to consider
       :param int res: output resolution
       :param str output_format: output format, it is possible to use all the
                             supported GDAL format
       :param int epsg: the EPSG code for the projection of output file
       :param str wkt: the WKT string for the projection of output file
       :param str resample: the resampling method to use
       :param bool vrt: True to read GDAL VRT file created with
                        createMosaicGDAL
    """

    def __init__(self, hdf_name, prefix, subset, res, output_format="GTiff",
                 epsg=None, wkt=None, resample='NEAREST_NEIGHBOR', vrt=False):
        """Function for the initialize the object"""
        # Open source dataset
        self.in_name = hdf_name
        self.src_ds = gdal.Open(self.in_name)
        self.layers = self.src_ds.GetSubDatasets()
        self.output_pref = prefix
        self.resolution = res
        if epsg:
            self.dst_srs = osr.SpatialReference()
            self.dst_srs.ImportFromEPSG(int(epsg))
            self.dst_wkt = self.dst_srs.ExportToWkt()
        elif wkt:
            # noinspection PyBroadException
            try:
                f = open(wkt)
                self.dst_wkt = f.read()
                f.close()
            except Exception:
                self.dst_wkt = wkt
        else:
            raise Exception('You have to set one of the following option: '
                            '"epsg", "wkt"')
        # error threshold the same value as gdal warp
        self.error_threshold = 0.125
        self.resampling = self.getResampling(resample)
        if isinstance(subset, list):
            self.subset = subset
        elif isinstance(subset, str):
            self.subset = subset.replace('(', '').replace(')', '').strip().split()
        else:
            raise Exception('Type for subset parameter not supported')
        self.driver = gdal.GetDriverByName(output_format)
        self.vrt = vrt
        if self.driver is None:
            raise Exception('Format driver %s not found, pick a supported '
                            'driver.' % output_format)

    @staticmethod
    def getResampling(res):
        """Return the GDAL resampling method

           :param str res: the string of resampling method
        """
        if res == 'AVERAGE':
            return gdal.GRA_Average
        elif res == 'BILINEAR' or res == 'BICUBIC':
            return gdal.GRA_Bilinear
        elif res == 'LANCZOS':
            return gdal.GRA_Lanczos
        elif res == 'MODE':
            return gdal.GRA_Mode
        elif res == 'NEAREST_NEIGHBOR':
            return gdal.GRA_NearestNeighbour
        elif res == 'CUBIC_CONVOLUTION' or res == 'CUBIC':
            return gdal.GRA_Cubic
        elif res == 'CUBIC_SPLINE':
            return gdal.GRA_CubicSpline

    @staticmethod
    def _boundingBox(src):
        """Obtain the bounding box of raster in the new coordinate system

           :param src: a GDAL dataset object

           :return: a bounding box value in lists
        """
        src_GeoTransform = src.GetGeoTransform(can_return_null=True)

        src_bbox_cells = ((0., 0.), (0, src.RasterYSize), (src.RasterXSize, 0),
                          (src.RasterXSize, src.RasterYSize))

        geo_pts_x = []
        geo_pts_y = []
        for x, y in src_bbox_cells:
            x2 = src_GeoTransform[0] + src_GeoTransform[1] * x + src_GeoTransform[2] * y
            y2 = src_GeoTransform[3] + src_GeoTransform[4] * x + src_GeoTransform[5] * y
            geo_pts_x.append(x2)
            geo_pts_y.append(y2)
        return ((min(geo_pts_x), min(geo_pts_y)), (max(geo_pts_x),
                                                   max(geo_pts_y)))

    @staticmethod
    def _calculateRes(min_value, max_value, res):
        """Calculate the number of pixel from extent and resolution

           :param float min_value: minimum value of extent
           :param float max_value: maximum value of extent
           :param int res: resolution of output raster

           :return: integer number with the number of pixels
        """
        return int(round((max_value - min_value) / res))

    def _createWarped(self, raster):
        """Create a warped VRT file to fetch default values for target raster
        dimensions and geo_transform

        :param str raster: the name of raster, for HDF have to be one subset
        """
        src = gdal.Open(raster)
        tmp_ds = gdal.AutoCreateWarpedVRT(src, src.GetProjection(),
                                          self.dst_wkt, self.resampling,
                                          self.error_threshold)

        if not self.resolution:
            self.dst_X_size = tmp_ds.RasterXSize
            self.dst_Y_size = tmp_ds.RasterYSize
            self.dst_gt = tmp_ds.GetGeoTransform()
        else:
            bbox = self._boundingBox(tmp_ds)
            self.dst_X_size = self._calculateRes(bbox[0][0], bbox[1][0],
                                                 self.resolution)
            self.dst_Y_size = self._calculateRes(bbox[0][1], bbox[1][1],
                                                 self.resolution)
            if self.dst_X_size == 0:
                raise Exception('Invalid number of pixel 0 for X size. The '
                                'problem could be in an invalid value of '
                                'resolution')
            elif self.dst_Y_size == 0:
                raise Exception('Invalid number of pixel 0 for Y size. The '
                                'problem could be in an invalid value of '
                                'resolution')
            self.dst_gt = [bbox[0][0], self.resolution, 0.0, bbox[1][1], 0.0,
                           -self.resolution]
        tmp_ds = None
        src = None
        return 0

    @staticmethod
    def _progressCallback(pct, message, user_data):
        """For the progress status"""
        return 1  # 1 to continue, 0 to stop

    def _reprojectOne(self, input_file, quiet=False):
        """Reproject a single subset of MODIS product

        l = complete name of input dataset
        """
        l_src_ds = gdal.Open(input_file)
        meta = l_src_ds.GetMetadata()
        band = l_src_ds.GetRasterBand(1)
        if '_FillValue' in list(meta.keys()):
            fill_value = meta['_FillValue']
        elif band.GetNoDataValue():
            fill_value = band.GetNoDataValue()
        else:
            fill_value = None
        datatype = gdal.GDT_Float32
        # noinspection PyBroadException
        try:
            band_name = input_file.split(':')[-1]
            band_name = band_name.strip('"')
            if 'NDVI' in band_name:
                l_name = 'NDVI'
            elif 'EVI' in band_name:
                l_name = 'EVI'
            elif 'VI Quality' in band_name:
                l_name = 'VIQuality'
            elif 'red' in band_name:
                l_name = 'Red'
            elif 'NIR' in band_name:
                l_name = 'NIR'
            elif 'blue' in band_name:
                l_name = 'Blue'
            elif 'MIR' in band_name:
                l_name = 'MIR'
            elif 'view zenith' in band_name:
                l_name = 'ViewZenith'
            elif 'sun zenith' in band_name:
                l_name = 'SunZenith'
            elif 'relative azimuth' in band_name:
                l_name = 'RelativeAzimuth'
            elif 'day of the year' in band_name:
                l_name = 'DayOfYear'
            elif 'pixel reliability' in band_name:
                l_name = 'pixelReliability'
            elif band_name.endswith('_1'):
                l_name = band_name[:-2]
            else:
                l_name = band_name
            out_name = "{pref}_{lay}.TIF".format(pref=os.path.basename(self.output_pref),
                                                 lay=l_name)
        except Exception:
            out_name = "{pref}.TIF".format(pref=self.output_pref)
        if self.vrt:
            out_name = "{pref}.TIF".format(pref=self.output_pref)
        try:
            if not os.path.exists(self.output_pref) or not os.path.isdir(self.output_pref):
                safe_make_dir(self.output_pref)
            if os.path.exists(os.path.join(self.output_pref, out_name)) and os.path.isfile(
                    os.path.join(self.output_pref, out_name)):
                safe_remove_file(os.path.join(self.output_pref, out_name))
            dst_ds = self.driver.Create(os.path.join(self.output_pref, out_name),
                                        self.dst_X_size, self.dst_Y_size,
                                        l_src_ds.RasterCount, datatype)
        except Exception:
            raise Exception('Not possible to create dataset %s' % out_name)
        dst_ds.SetProjection(self.dst_wkt)
        dst_ds.SetGeoTransform(self.dst_gt)
        if fill_value:
            dst_ds.GetRasterBand(1).SetNoDataValue(float(fill_value))
            dst_ds.GetRasterBand(1).Fill(float(fill_value))
        cbk = self._progressCallback
        # value for last parameter of above self._progressCallback
        cbk_user_data = None
        try:
            gdal.ReprojectImage(l_src_ds, dst_ds, l_src_ds.GetProjection(),
                                self.dst_wkt, self.resampling, 0,
                                self.error_threshold, cbk, cbk_user_data)
            if not quiet:
                print("Layer {name} reprojected".format(name=input_file))
        except Exception:
            raise Exception('Not possible to reproject dataset '
                            '{name}'.format(name=input_file))
        dst_ds.SetMetadata(meta)
        if dst_ds is not None:
            dst_ds.FlushCache()
        if l_src_ds is not None:
            l_src_ds.FlushCache()
        dst_ds = None
        l_src_ds = None
        return os.path.join(self.output_pref, out_name)

    def run_vrt_separated(self):
        """Reproject VRT created by createMosaicGDAL, function write_vrt with
        separated=True
        """
        self._createWarped(self.in_name)
        self._reprojectOne(self.in_name)
        print("Dataset '{name}' reprojected".format(name=self.in_name))

    def run(self, quiet=False):
        """Reproject all the subset of chosen layer"""
        if self.vrt:
            self.run_vrt_separated()
            return
        else:
            output_list = []
            self._createWarped(self.layers[0][0])
            n = 0
            for i in self.subset:
                if str(i) == '1':
                    res = self._reprojectOne(self.layers[n][0], quiet=quiet)
                    if not is_file_in_use(res):
                        pass
                    if res not in output_list:
                        output_list.append(res)
                n = n + 1
            if not quiet:
                print("All layer for dataset '{name}' "
                      "reprojected".format(name=self.in_name))
            return output_list


class ModisConverter(BaseConverter):
    def __init__(self, input_data, output_data, tile_size=256, max_workers=16, scene_based=True, subset='full',
                 log_filename="COG_debug.log", enable_logging=True, log_level=logging.INFO):
        self.convert_input_data = input_data
        self.convert_output_data = output_data
        self.subset = subset
        self.scene_based = scene_based  # 是否按照USGS给出的Landsat解压组织的文件目录
        self.retries = 5
        super(ModisConverter, self).__init__([], [], tile_size=tile_size, max_workers=max_workers,
                                             log_filename=log_filename, enable_logging=enable_logging,
                                             log_level=log_level)

    def convert_to_cog(self, input_file, output_file, tile_size, log_filename='debug.log', log_level=logging.INFO):
        self.reset_logger(log_filename, log_level)
        if not os.path.exists(input_file):
            self.handle_error(f"Input file {input_file} does not exist.", False)
            return None
        if is_file_in_use(input_file):
            self.handle_error(f"Input file {input_file} is in use.", False)
            return None
        if not os.path.exists(os.path.dirname(output_file)):
            safe_make_dir(os.path.dirname(output_file))
        retries = 0
        while retries < self.retries:
            if not is_same_file_dir(input_file, output_file) or not is_same_file_names(os.path.basename(input_file),
                                                                                       os.path.basename(output_file)):
                if os.path.exists(output_file):  # 如果输出文件tif已经存在，则删除
                    safe_remove_file(output_file)
            output_file = os.path.splitext(output_file)[0] + '.tiff'
            if os.path.exists(output_file):  # 如果临时文件tiff已经存在，则删除
                safe_remove_file(output_file)
            res = super().convert_to_cog(input_file, output_file, tile_size)
            if res is None:
                self.handle_error(f'Error occurred while converting GeoTIFF to COG: '
                                  f'{os.path.basename(input_file)}', False)
                time.sleep(5)
                retries += 1
            else:
                self.log_progress(
                    f"Successfully converted {os.path.basename(input_file)} to COG: {os.path.basename(output_file)}")
                break
        if retries >= self.retries:
            self.handle_error(f"Cannot converting GeoTIFF to COG, abort.", False)
        # noinspection DuplicatedCode
        # 定义要删除的扩展名列表
        extensions_to_remove = [".ovr", ".aux.xml", ".IMD"]

        def remove_files_with_extensions(directory, extensions):
            # 遍历指定目录下的所有文件
            for filename in os.listdir(directory):
                file_path = os.path.join(directory, filename)
                # 检查文件是否具有指定的扩展名并删除它们
                if os.path.isfile(file_path) and any(filename.endswith(ext) for ext in extensions):
                    safe_remove_file(file_path)

        # 删除 input_file 目录下的临时文件
        remove_files_with_extensions(os.path.dirname(input_file), extensions_to_remove)

        # 删除 output_file 目录下的临时文件
        remove_files_with_extensions(os.path.dirname(output_file), extensions_to_remove)
        if os.path.exists(input_file):
            safe_remove_file(input_file)
        if os.path.exists(output_file):
            safe_rename_file(output_file, output_file.replace('.tiff', '.tif'))
        output_file = output_file.replace('.tiff', '.tif')
        rm_overview_tif_path = output_file.replace('.tif', '_tmp.tif')
        if rm_overview_tif_path is not None and os.path.exists(rm_overview_tif_path):
            safe_remove_file(rm_overview_tif_path)
        return output_file

    def hdf_to_geotiff(self, input_hdf_file, output_dir):
        out_file_prefix = os.path.splitext(os.path.basename(input_hdf_file))[0]
        if out_file_prefix not in output_dir:
            output_dir = os.path.join(output_dir, out_file_prefix)
        try:
            if isinstance(self.subset, str) and self.subset.lower() == 'full':
                datasets = None
                if is_file_in_use(input_hdf_file):
                    self.handle_error(f"HDF file {input_hdf_file} is in use.", False)
                    return None
                datasets = gdal.Open(input_hdf_file)
                if datasets is None:
                    self.handle_error(f"Cannot open HDF file: {input_hdf_file}", False)
                    return None
                SubDatasetsNum = len(datasets.GetSubDatasets())
                datasets = None
                self.subset = [1 for _ in range(SubDatasetsNum)]
            output_band_list = convertModisGdal(hdf_name=input_hdf_file,
                                                prefix=output_dir,
                                                subset=self.subset, res=None, epsg=4326).run(quiet=True)
            if output_band_list is None:
                self.handle_error(f"Seems like no output band list is created: {input_hdf_file}", False)
                return []
            return output_band_list
        except Exception as e:
            self.handle_error(f"Error occurred while converting HDF to GeoTIFF: "
                              f"{os.path.basename(input_hdf_file)}, Error details: {str(e)}", False)
            return None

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
                    scene_files = get_file_or_dir(scene, 'all_files', ['.HDF', '.hdf'])
                    for file in scene_files:
                        filename_pattern = re.compile(scene_name + r'\.(HDF|hdf)$')
                        if filename_pattern.match(os.path.basename(file)):
                            band_list = self.hdf_to_geotiff(file, self.convert_output_data)
                            if band_list is None:
                                self.handle_error(f"Cannot create band_list: {file}", False)
                            input_path_list += band_list
                            for tif_file in band_list:
                                file_name, file_extension = os.path.splitext(os.path.basename(tif_file))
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
                input_hdf_list = get_file_or_dir(self.convert_input_data, 'all_files',
                                                 ['.hdf', '.HDF'])
                input_path_list = []
                output_path_list = []
                for file in input_hdf_list:
                    band_list = self.hdf_to_geotiff(file, self.convert_output_data)
                    input_path_list += band_list
                for file in input_path_list:
                    file_name, file_extension = os.path.splitext(os.path.basename(file))
                    hdf_dirname = os.path.basename(os.path.dirname(file))
                    if new_extension:
                        if not new_extension.startswith("."):
                            new_extension = "." + new_extension
                        output_path_list.append(
                            os.path.join(self.convert_output_data, hdf_dirname, file_name + new_extension))
                    else:
                        output_path_list.append(
                            os.path.join(self.convert_output_data, hdf_dirname, file_name + file_extension))
                self.input_data_list = input_path_list
                self.output_data_list = output_path_list
        self.convert_to_cog_multi()
        end_time = time.time()
        self.log_progress(f"COG conversion running time: {end_time - start_time} Seconds")


if __name__ == '__main__':
    input_path = r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils\Downloader\modis'
    output_path = r'./modis_cog'

    converter = ModisConverter(input_path, output_path, max_workers=1, scene_based=True)
    band_list = converter.hdf_to_geotiff(r'D:\Desktop\SatelliteDataUtils\SatelliteDataUtils\modis\MYD13A1.A2023121.h29v07.061.2023143221758\MYD13A1.A2023121.h29v07.061.2023143221758.hdf', './')
    for band in band_list:
        converter.convert_to_cog(band, band.replace('.TIF', '.tif'), 128)
    # converter.run_conversion()
