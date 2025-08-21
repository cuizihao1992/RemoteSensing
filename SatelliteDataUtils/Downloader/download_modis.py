import earthaccess
import requests
from tqdm import tqdm
import os

os.environ['http_proxy'] = 'http://120.0.0.1:7890'

earthaccess.login()

granules = earthaccess.search_data(
    short_name='MOD13A1',
    # version='006',
    bounding_box=(-10, 20, 10, 50),
    temporal=("2021-01", "2021-12"),
    count=1000
)

earthaccess.download(granules, r'D:\temp\modis', threads = 4)

# url = 'https://data.lpdaac.earthdatacloud.nasa.gov/lp-prod-protected/MOD09A1.061/MOD09A1.A2020361.h17v06.061.2021012073719/MOD09A1.A2020361.h17v06.061.2021012073719.hdf'
# filepath = r'D:\temp\modis\MOD09A1.A2020361.h17v06.061.2021012073719.hdf'
#
# response = requests.get(url, stream=True)

# Sizes in bytes.
# total_size = int(response.headers.get("content-length", 0))
# block_size = 1024
#
# with tqdm(total=total_size, unit="B", unit_scale=True) as progress_bar:
#     with open(filepath, "wb") as file:
#         for data in response.iter_content(block_size):
#             progress_bar.update(len(data))
#             file.write(data)
#
# if total_size != 0 and progress_bar.n != total_size:
#     raise RuntimeError("Could not download file")

# data_links = [granule.data_links() for granule in granules]
# earthaccess.download(granules, r'D:\temp\modis', threads = 4)