import os
import logging
import inspect
from tqdm import tqdm

from SatelliteDataUtils.FileHandler.BaseFileHandler import safe_make_dir


class BaseLogger:
    def __init__(self, log_filename='debug.log', enable_logging=True, log_level=logging.INFO, console_log=False):
        self.enable_logging = enable_logging
        if isinstance(log_level, str):
            log_level = getattr(logging, log_level.upper())
        self.log_level = log_level
        self.logger = None  # 将logger设置为None，每个任务时动态生成
        self.log_filename = log_filename  # 用于保存当前日志文件名
        self.console_log = console_log
        if self.enable_logging and self.logger is None:
            self.configure_logger()

    def configure_logger(self):
        if not self.logger:
            self.logger = logging.getLogger(self.log_filename)
            self.logger.setLevel(self.log_level)
            if not os.path.exists("log"):
                safe_make_dir("log")
            # Check if a FileHandler already exists
            existing_file_handler = next(
                (handler for handler in self.logger.handlers
                 if isinstance(handler, logging.FileHandler) and handler.baseFilename ==
                 os.path.abspath(os.path.join('log', self.log_filename))),
                None
            )
            if not existing_file_handler:
                file_handler = logging.FileHandler(os.path.join('log', self.log_filename))
                file_handler.setLevel(self.log_level)
                formatter = logging.Formatter(
                    '%(asctime)s - %(levelname)s - %(caller_filename)s - %(caller_func_name)s '
                    '- %(caller_lineno)d - %(message)s')
                file_handler.setFormatter(formatter)
                self.logger.addHandler(file_handler)
                separator_line = '-' * 80
                self.log_progress(separator_line)
                print(f'Now logging to {os.path.abspath(os.path.join("log", self.log_filename))}\n'
                      f'To view log messages in real-time, run the following command in a separate terminal:\n'
                      f'Linux command: tail -f {os.path.abspath(os.path.join("log", self.log_filename))}\n'
                      f'Windows command(powershell): cat {os.path.abspath(os.path.join("log", self.log_filename))} -Wait -Tail 10\n'
                      f'Use Ctrl+C to stop viewing log messages in real-time')

    def reset_logger(self, log_filename='debug.log', log_level=logging.INFO):
        self.log_filename = log_filename
        self.log_level = log_level
        self.logger = logging.getLogger(self.log_filename)
        self.logger.setLevel(self.log_level)
        if not os.path.exists("log"):
            safe_make_dir("log")
        # Check if a FileHandler already exists
        existing_file_handler = next(
            (handler for handler in self.logger.handlers
             if isinstance(handler, logging.FileHandler) and handler.baseFilename ==
             os.path.abspath(os.path.join('log', self.log_filename))),
            None
        )
        if not existing_file_handler:
            file_handler = logging.FileHandler(os.path.join('log', self.log_filename))
            file_handler.setLevel(self.log_level)
            formatter = logging.Formatter(
                '%(asctime)s - %(levelname)s - %(caller_filename)s - %(caller_func_name)s '
                '- %(caller_lineno)d - %(message)s')
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

    def handle_error(self, message, raise_error=True):  # 错误处理逻辑，可以记录错误日志或抛出自定义异常
        frame_info = inspect.stack()[1]
        caller_filename = os.path.basename(frame_info[1])
        caller_lineno = frame_info[2]
        caller_func_name = frame_info[3]
        if self.enable_logging:
            self.logger.error(message, extra={'caller_filename': caller_filename,
                                              'caller_lineno': caller_lineno, 'caller_func_name': caller_func_name})
        if self.console_log:
            print(message)
        if raise_error:
            raise RuntimeError(message)

    def log_progress(self, message):
        frame_info = inspect.stack()[1]
        caller_filename = os.path.basename(frame_info[1])
        caller_lineno = frame_info[2]
        caller_func_name = frame_info[3]
        if self.enable_logging:
            self.logger.info(message, extra={'caller_filename': caller_filename,
                                             'caller_lineno': caller_lineno, 'caller_func_name': caller_func_name})
            if self.console_log:
                tqdm.write(message)

    def log_warning(self, message):
        frame_info = inspect.stack()[1]
        caller_filename = os.path.basename(frame_info[1])
        caller_lineno = frame_info[2]
        caller_func_name = frame_info[3]
        if self.enable_logging:
            self.logger.warning(message, extra={'caller_filename': caller_filename,
                                                'caller_lineno': caller_lineno, 'caller_func_name': caller_func_name})
            if self.console_log:
                print(message)

    def close_logger(self):
        """Close and remove all handlers of the logger."""
        if self.logger:
            handlers = self.logger.handlers[:]
            for handler in handlers:
                handler.close()
                self.logger.removeHandler(handler)