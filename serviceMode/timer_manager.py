# timer_manager.py
"""
统一的Timer管理器
用于管理所有定时器，避免定时器堆积和资源泄漏
"""
import threading
from typing import Dict, List, Callable, Any, Optional
from logger import get_child_logger

logger = get_child_logger('timer_manager')


class TimerManager:
    """单例模式的Timer管理器"""
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(TimerManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._timers: Dict[str, threading.Timer] = {}
        self._timer_lock = threading.RLock()
        logger.info("TimerManager初始化完成")
    
    def start_timer(self, name: str, interval: float, function: Callable, 
                   args: Optional[List] = None, kwargs: Optional[Dict] = None,
                   daemon: bool = True) -> bool:
        """
        启动一个定时器
        
        参数:
            name: 定时器名称（唯一标识）
            interval: 定时时间（秒）
            function: 要执行的函数
            args: 位置参数
            kwargs: 关键字参数
            daemon: 是否为守护线程
        
        返回:
            bool: 是否成功启动
        """
        with self._timer_lock:
            # 如果已存在同名定时器，先取消
            if name in self._timers:
                logger.debug(f"取消已存在的定时器: {name}")
                self.cancel_timer(name)
            
            try:
                if args is None:
                    args = []
                if kwargs is None:
                    kwargs = {}
                
                timer = threading.Timer(interval, function, args=args, kwargs=kwargs)
                timer.daemon = daemon
                timer.start()
                self._timers[name] = timer
                logger.info(f"定时器 '{name}' 已启动，间隔: {interval}秒")
                return True
            except Exception as e:
                logger.error(f"启动定时器 '{name}' 失败: {e}")
                return False
    
    def cancel_timer(self, name: str) -> bool:
        """取消指定的定时器"""
        with self._timer_lock:
            if name in self._timers:
                try:
                    timer = self._timers[name]
                    timer.cancel()
                    del self._timers[name]
                    logger.info(f"定时器 '{name}' 已取消")
                    return True
                except Exception as e:
                    logger.error(f"取消定时器 '{name}' 失败: {e}")
                    return False
            else:
                logger.debug(f"定时器 '{name}' 不存在")
            return False
    
    def cancel_all_timers(self):
        """取消所有定时器"""
        with self._timer_lock:
            timer_names = list(self._timers.keys())
            for name in timer_names:
                self.cancel_timer(name)
            logger.info(f"已取消所有定时器，共 {len(timer_names)} 个")
    
    def timer_exists(self, name: str) -> bool:
        """检查定时器是否存在"""
        with self._timer_lock:
            exists = name in self._timers
            logger.debug(f"定时器 '{name}' 存在: {exists}")
            return exists
    
    def get_timer_count(self) -> int:
        """获取当前定时器数量"""
        with self._timer_lock:
            count = len(self._timers)
            logger.debug(f"当前定时器数量: {count}")
            return count


# 全局单例实例
timer_manager = TimerManager()