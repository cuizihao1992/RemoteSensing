import platform
if platform.system() == 'Linux':
    import fcntl
elif platform.system() == 'Windows':
    import msvcrt
import os
import platform
import time



def get_file_or_dir(input_data, option='dirs', file_extension=None):
    try:
        if file_extension:
            if not isinstance(file_extension, (list, tuple, str)):
                raise ValueError("file_extension should be a string or a list/tuple of strings.")
            file_extension = [file_extension] if isinstance(file_extension, str) else file_extension
        if option == 'dirs':
            return [os.path.join(input_data, d) for d in os.listdir(input_data)
                    if os.path.isdir(os.path.join(input_data, d))]
        elif option == 'files_in_dirs':
            if file_extension:
                return [os.path.join(input_data, d, f) for d in os.listdir(input_data)
                        if os.path.isdir(os.path.join(input_data, d))
                        for f in os.listdir(os.path.join(input_data, d))
                        if os.path.isfile(os.path.join(input_data, d, f))
                        and any(f.endswith(ext) for ext in file_extension)]
            else:
                return [os.path.join(input_data, d, f) for d in os.listdir(input_data)
                        if os.path.isdir(os.path.join(input_data, d))
                        for f in os.listdir(os.path.join(input_data, d))
                        if os.path.isfile(os.path.join(input_data, d, f))]
        elif option == 'dirs_and_files':
            return [os.path.join(input_data, item) for item in os.listdir(input_data)]
        elif option == 'all_files':
            if file_extension:
                return [os.path.join(dp, f) for dp, dn, filenames in os.walk(input_data)
                        for f in filenames if any(f.endswith(ext) for ext in file_extension)]
            else:
                return [os.path.join(dp, f) for dp, dn, filenames in os.walk(input_data) for f in filenames]
        else:
            raise ValueError(
                "Invalid option. Choose from 'dirs', 'files_in_dirs', 'dirs_and_files', or 'all_files'.")
    except ValueError as ve:
        print(f"ValueError: {str(ve)}")
        return None
    except Exception as e:
        print(f"An error occurred: {str(e)}")
        return None


def is_same_file_names(file1, file2):
    system_platform = platform.system()
    file1_name, file1_ext = os.path.splitext(file1)
    file2_name, file2_ext = os.path.splitext(file2)
    # 如果是Windows系统，将文件名转换为小写以便不区分大小写
    if system_platform == 'Windows':
        file1_ext = file1_ext.lower()
        file2_ext = file2_ext.lower()

    # 比较文件名和扩展名是否相同
    if file1_name == file2_name and file1_ext == file2_ext:
        return True
    else:
        return False


def is_same_file_dir(file1_path, file2_path):
    if os.path.dirname(file1_path) == os.path.dirname(file2_path):
        return True
    else:
        return False


def safe_remove_file(file_path):
    try:
        os.remove(file_path)
    except PermissionError:
        pass
    except FileNotFoundError:
        pass


def safe_rename_file(file_path, new_file_path):
    try:
        os.rename(file_path, new_file_path)
    except FileExistsError:
        pass
    except PermissionError:
        pass


def safe_make_dir(dir_path):
    try:
        os.makedirs(dir_path, exist_ok=True)
    except PermissionError:
        pass
    except FileExistsError:
        pass
    except Exception:
        pass

# def is_file_in_use(file_path, timeout=120):
#     start_time = time.time()
#     while True:
#         try:
#             # 尝试以写模式打开文件
#             with gdal.Open(file_path) as f:
#                 pass  # 什么都不做，只是打开文件而已
#             # 如果成功打开文件，说明文件没有被使用
#             return False
#         except PermissionError:
#             # 如果抛出了异常，说明文件正在被其他进程使用
#             if timeout is not None and time.time() - start_time >= timeout:
#                 # 如果设置了超时时间且超时，则停止等待
#                 return True
#             # 继续等待
#             time.sleep(1)
#         except Exception:
#             # 如果抛出了异常，说明文件正在被其他进程使用
#             if timeout is not None and time.time() - start_time >= timeout:
#                 # 如果设置了超时时间且超时，则停止等待
#                 return True
#             # 继续等待
#             time.sleep(1)

# def is_file_in_use(file_path):
#     wm = pyinotify.WatchManager()  # 创建 WatchManager 实例
#     notifier = pyinotify.Notifier(wm)  # 创建 Notifier 实例
#     # 添加要监视的路径
#     wm.add_watch(file_path, pyinotify.ALL_EVENTS, rec=False)
#
#     try:
#         notifier.loop()  # 进入事件循环，监视文件变化，设置超时时间
#         return False
#     except KeyboardInterrupt:
#         notifier.stop()  # 捕获键盘中断，停止监视
#         return True  # 超时退出，返回 True
#     except Exception:
#         notifier.stop()
#         return True  # 超时退出，返回 True


def is_file_in_use(filename, max_wait_time=400, retry_interval=5):
    start_time = time.time()
    file_handle = None
    file_size = os.path.getsize(filename)
    while True:
        try:
            if file_size != os.path.getsize(filename):
                file_size = os.path.getsize(filename)
                raise Exception
            if not os.access(filename, os.W_OK):
                raise Exception
            if platform.system() == 'Linux':
                # 打开文件以获取独占锁
                with open(filename, 'ab') as file_handle:
                    # 尝试获取独占锁
                    fcntl.flock(file_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif platform.system() == 'Windows':
                # 尝试获取独占锁
                with open(filename, 'ab') as file_handle:
                    msvcrt.locking(file_handle.fileno(), msvcrt.LK_LOCK, 1)
            return False
        except Exception as e:
            # 如果获取锁失败，则表示文件正在被占用
            if time.time() - start_time >= max_wait_time:
                return True  # 超出最大等待时间，返回True
            else:
                time.sleep(retry_interval)
        finally:
            try:
                if file_handle is not None:
                    # 关闭文件
                    file_handle.close()
            except UnboundLocalError:
                pass  # 如果文件打开失败，就不需要关闭
