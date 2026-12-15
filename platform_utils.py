# platform_utils.py
"""
平台工具模块 - 封装所有平台差异化操作
支持 Windows x86 和 Debian arm64 平台
"""
import os
import sys
import platform
import subprocess
import threading
from typing import Optional, Tuple, List, Any
from pathlib import Path
from logger import get_child_logger

logger = get_child_logger('platform_utils')

# # ========== 修复循环导入：使用标准 logging 而不是自定义 logger ==========
# import logging

# # 创建自己的 logger，避免循环导入
# logger = logging.getLogger('platform_utils')
# # 如果没有配置 handler，添加一个控制台 handler


class PlatformUtils:
    """平台工具类 - 封装所有平台差异化操作"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self._system = platform.system().lower()
        self._is_windows = self._system == 'windows'
        self._is_linux = self._system == 'linux'
        self._is_darwin = self._system == 'darwin'
        
        # 架构信息
        self._machine = platform.machine().lower()
        self._is_x86 = self._machine in ('x86_64', 'amd64', 'i386', 'i686')
        self._is_arm = self._machine in ('aarch64', 'arm64', 'armv7l', 'armv6l')
        
        # Windows 特定模块（延迟加载）
        self._msvcrt = None
        # Linux 特定模块（延迟加载）
        self._fcntl = None
        
        logger.info(f"平台初始化: system={self._system}, machine={self._machine}")
    
    # ===========================================================================
    # 1. 平台属性获取
    # ===========================================================================
    @property
    def is_windows(self) -> bool:
        """是否为 Windows 系统"""
        return self._is_windows
    
    @property
    def is_linux(self) -> bool:
        """是否为 Linux 系统"""
        return self._is_linux
    
    @property
    def is_x86(self) -> bool:
        """是否为 x86 架构"""
        return self._is_x86
    
    @property
    def is_arm(self) -> bool:
        """是否为 ARM 架构"""
        return self._is_arm
    
    def get_platform_info(self) -> dict:
        """获取完整平台信息"""
        return {
            'system': self._system,
            'machine': self._machine,
            'is_windows': self._is_windows,
            'is_linux': self._is_linux,
            'is_x86': self._is_x86,
            'is_arm': self._is_arm,
            'python_version': sys.version,
            'platform': platform.platform()
        }
    
    # ===========================================================================
    # 2. SDK 库路径获取
    # ===========================================================================
    def get_sdk_lib_path(self, base_dir: str) -> Optional[str]:
        """
        根据当前平台获取对应的 SDK 库路径
        
        参数:
            base_dir: SDK 库所在的基础目录
        
        返回:
            平台对应的库目录路径，如果不支持则返回 None
        """
        lib_dir = Path(base_dir)
        
        if self._is_windows:
            if self._is_x86:
                # Windows 32 位
                return str(lib_dir / 'x86')
            else:
                # Windows 64 位
                return str(lib_dir / 'x86_64')
        
        elif self._is_linux:
            if self._is_arm:
                # Linux ARM64
                return str(lib_dir / 'arm64')
            elif self._is_x86:
                # Linux x86_64
                return str(lib_dir / 'x86_64')
        
        logger.error(f"不支持的平台: {self._system}/{self._machine}")
        return None
    
    def get_sdk_lib_name(self) -> str:
        """获取平台对应的 SDK 库名称"""
        if self._is_windows:
            if self._is_x86:
                return 'FpSdk.dll'
            else:
                return 'FpSdk_64.dll'
        else:  # Linux
            if self._is_arm:
                return 'libFpSdk_arm64.so'
            else:
                return 'libFpSdk_64.so'
    
    # ===========================================================================
    # 3. 跨平台文件操作
    # ===========================================================================
    def open_file_explorer(self, path: str):
        """跨平台打开文件资源管理器"""
        path = os.path.abspath(path)
        
        if self._is_windows:
            # Windows: 使用 explorer
            if os.path.isfile(path):
                os.startfile(path)
            else:
                os.startfile(os.path.dirname(path))
        elif self._is_linux:
            # Linux: 使用 xdg-open
            target = path if os.path.isfile(path) else os.path.dirname(path)
            subprocess.run(['xdg-open', target], check=False)
        elif self._is_darwin:
            # macOS: 使用 open
            target = path if os.path.isfile(path) else os.path.dirname(path)
            subprocess.run(['open', target], check=False)
        else:
            logger.warning(f"不支持的平台: {self._system}")
    
    def get_newline(self) -> str:
        """获取平台换行符"""
        return '\r\n' if self._is_windows else '\n'
    
    # ===========================================================================
    # 4. 跨平台文件锁（可选）
    # ===========================================================================
    def acquire_file_lock(self, file_obj):
        """
        获取文件锁（跨平台）
        
        Windows 使用 msvcrt.locking
        Linux 使用 fcntl.flock
        """
        if self._is_windows:
            if self._msvcrt is None:
                import msvcrt
                self._msvcrt = msvcrt
            try:
                self._msvcrt.locking(file_obj.fileno(), self._msvcrt.LK_LOCK, 1)
                return True
            except Exception as e:
                logger.error(f"Windows 文件锁失败: {e}")
                return False
        elif self._is_linux:
            if self._fcntl is None:
                import fcntl
                self._fcntl = fcntl
            try:
                self._fcntl.flock(file_obj.fileno(), self._fcntl.LOCK_EX | self._fcntl.LOCK_NB)
                return True
            except Exception as e:
                logger.error(f"Linux 文件锁失败: {e}")
                return False
        return True  # 其他平台不处理
    
    def release_file_lock(self, file_obj):
        """释放文件锁"""
        if self._is_windows and self._msvcrt:
            try:
                self._msvcrt.locking(file_obj.fileno(), self._msvcrt.LK_UNLCK, 1)
            except:
                pass
        elif self._is_linux and self._fcntl:
            try:
                self._fcntl.flock(file_obj.fileno(), self._fcntl.LOCK_UN)
            except:
                pass
    
    # ===========================================================================
    # 5. 跨平台进程管理
    # ===========================================================================
    def get_process_start_method(self) -> str:
        """获取多进程启动方式"""
        return 'spawn' if self._is_windows else 'fork'
    
    def kill_process(self, pid: int):
        """跨平台终止进程"""
        if self._is_windows:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], check=False)
        else:
            os.kill(pid, 9)
    
    # ===========================================================================
    # 6. 环境变量处理
    # ===========================================================================
    def set_env_path(self, key: str, path: str):
        """设置环境变量（处理路径分隔符）"""
        if self._is_windows:
            path = path.replace('/', '\\')
        os.environ[key] = path
    
    def add_to_path(self, path: str):
        """添加路径到 PATH 环境变量"""
        current = os.environ.get('PATH', '')
        sep = ';' if self._is_windows else ':'
        if path not in current:
            os.environ['PATH'] = f"{path}{sep}{current}"
    
    # ===========================================================================
    # 7. 串口设备路径（如果需要）
    # ===========================================================================
    def get_serial_port_name(self, port_number: int) -> str:
        """
        获取串口设备名称
        
        Windows: COM1, COM2, ...
        Linux: /dev/ttyS0, /dev/ttyUSB0, ...
        """
        if self._is_windows:
            return f"COM{port_number}"
        else:
            # Linux 通常使用 ttyS* 或 ttyUSB*
            return f"/dev/ttyS{port_number}"
    
    # ===========================================================================
    # 8. 临时目录
    # ===========================================================================
    def get_temp_dir(self) -> str:
        """获取临时目录"""
        if self._is_windows:
            return os.environ.get('TEMP', os.environ.get('TMP', 'C:\\Temp'))
        else:
            return '/tmp'


# 全局实例
platform_utils = PlatformUtils()