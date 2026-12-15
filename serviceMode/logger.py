# logger.py
"""
统一的日志管理模块
提供应用程序级别的日志记录功能
"""
import os
import logging
from logging.handlers import RotatingFileHandler
import threading

# 获取当前工作目录
current_dir = os.getcwd()

# 创建logs子目录
logs_dir = os.path.join(current_dir, 'logs')
if not os.path.exists(logs_dir):
    os.makedirs(logs_dir)

# 创建日志文件路径
main_log_file = os.path.join(logs_dir, 'FINGERPRINT.log')


def setup_logger(name=__name__, log_file=None, level=logging.INFO, max_bytes=1*1024*1024, backup_count=10):
    """
    设置并返回一个日志记录器
    
    参数:
        name: 日志记录器名称
        log_file: 日志文件路径，None则使用默认
        level: 日志级别
        max_bytes: 单个日志文件最大字节数（默认1MB）
        backup_count: 保留的备份文件数量（默认10个）
    
    返回:
        配置好的日志记录器
    """
    if log_file is None:
        log_file = main_log_file
    
    # 创建日志记录器
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # 清除已有的处理器，避免重复
    if logger.handlers:
        logger.handlers.clear()
    
    # 创建文件处理器（支持轮转）
    file_handler = RotatingFileHandler(
        log_file, 
        maxBytes=max_bytes, 
        backupCount=backup_count,
        encoding='utf-8'
    )
    file_handler.setLevel(level)
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    
    # 定义日志格式
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # 添加处理器
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


# 创建全局根日志记录器
logger = setup_logger('FINGPRINT')


def get_level_name(level):
    """获取日志级别的字符串名称"""
    level_names = {
        logging.DEBUG: 'DEBUG',
        logging.INFO: 'INFO',
        logging.WARNING: 'WARNING',
        logging.ERROR: 'ERROR',
        logging.CRITICAL: 'CRITICAL'
    }
    return level_names.get(level, str(level))


def start_logging():
    """测试日志配置"""
    logger.info("=" * 60)
    logger.info(f"日志系统初始化完成")
    logger.info(f"日志文件: {main_log_file}")
    logger.info(f"最大文件大小: 1MB, 备份数量: 10")
    logger.info("=" * 60)


# 线程安全的日志记录装饰器
_log_lock = threading.RLock()


def synchronized_log(log_func):
    """线程安全的日志记录装饰器"""
    def wrapper(*args, **kwargs):
        with _log_lock:
            return log_func(*args, **kwargs)
    return wrapper


# 创建线程安全的日志方法
debug = synchronized_log(logger.debug)
info = synchronized_log(logger.info)
warning = synchronized_log(logger.warning)
error = synchronized_log(logger.error)
critical = synchronized_log(logger.critical)


def get_child_logger(name):
    """获取子日志记录器"""
    return logger.getChild(name)