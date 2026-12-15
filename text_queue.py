#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文本队列单例类 - 用于线程安全的GUI文本显示
"""
import queue
import threading
from typing import Optional

from logger import get_child_logger

logger = get_child_logger('text_queue')


class TextQueue:
    """文本队列单例类，用于线程安全的GUI文本显示"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, maxsize=1000):
        """实现单例模式"""
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self, maxsize=1000):
        """初始化队列（只执行一次）"""
        if self._initialized:
            return
            
        self.task_queue = queue.Queue(maxsize=maxsize)
        self.running = True
        self._initialized = True
        logger.debug(f"TextQueue单例初始化完成，最大队列大小: {maxsize}")
    
    def put(self, text: str):
        """向队列添加文本，队列满时丢弃旧消息"""
        try:
            self.task_queue.put_nowait(text)
        except queue.Full:
            try:
                self.task_queue.get_nowait()  # 丢弃最旧的
                self.task_queue.put_nowait(text)
                logger.debug("消息队列已满，丢弃一条旧消息")
            except:
                pass
    
    def get(self, timeout=1.0):
        """获取队列中的文本"""
        try:
            return self.task_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def stop(self):
        """停止队列处理"""
        self.running = False
        logger.debug("文本队列已停止")
    
    def clear(self):
        """清空队列"""
        cleared = 0
        while not self.task_queue.empty():
            try:
                self.task_queue.get_nowait()
                cleared += 1
            except queue.Empty:
                break
        if cleared > 0:
            logger.debug(f"清空了 {cleared} 条队列消息")
    
    def qsize(self) -> int:
        """获取队列大小"""
        return self.task_queue.qsize()
    
    def is_running(self) -> bool:
        """检查队列是否在运行"""
        return self.running


# 创建全局单例实例
text_queue = TextQueue()


def get_text_queue() -> TextQueue:
    """获取文本队列单例"""
    return text_queue