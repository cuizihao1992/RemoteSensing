import psycopg
from SatelliteDataUtils.Logger.BaseLogger import BaseLogger
import logging

class BaseSQLConnector(BaseLogger):
    def __init__(self, db_host, db_user, db_password, db_name, db_port,
                 log_filename='sql_debug.log', enable_logging=True, log_level=logging.INFO):
        super(BaseSQLConnector, self).__init__(log_filename, enable_logging, log_level)
        self.db_host = db_host
        self.db_user = db_user
        self.db_password = db_password
        self.db_name = db_name
        self.db_port = db_port
        self.connection = None

    def connect(self):
        try:
            self.connection = psycopg.connect(
                host=self.db_host,
                user=self.db_user,
                password=self.db_password,
                dbname=self.db_name,
                port=self.db_port
            )
            return self.connection
        except Exception as e:
            self.handle_error(f"Error connecting to the database: {str(e)}")
            return None

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.log_progress(f"Closed connection to database: {self.db_name}")

    def cursor(self):
        # 检查连接是否关闭，如果是，尝试重新连接
        if self.connection is None or self.connection.closed != 0:
            self.connect()
        # 返回连接的游标
        return self.connection.cursor()

    def commit(self):
        # 提交事务
        return self.connection.commit()

    def rollback(self):
        return self.connection.rollback()
