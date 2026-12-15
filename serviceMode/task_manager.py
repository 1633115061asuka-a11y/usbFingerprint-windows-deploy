# task_manager.py
"""
统一的线程任务管理器
用于管理所有后台线程，避免线程堆积和资源泄漏
"""
import threading
import queue
import time
from enum import Enum
from typing import Dict, Callable, Any, Optional, List
from logger import get_child_logger

logger = get_child_logger('task_manager')


class TaskPriority(Enum):
    """任务优先级"""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class Task:
    """任务类"""
    def __init__(self, name: str, func: Callable, priority: TaskPriority = TaskPriority.NORMAL):
        self.name = name
        self.func = func
        self.priority = priority
        self.created_at = time.time()
        self.started_at: Optional[float] = None
        self.completed_at: Optional[float] = None
        self.status = "pending"
        self.error: Optional[str] = None
        self.result: Any = None


class TaskManager:
    """单例模式的任务管理器"""
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(TaskManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        self.high_queue = queue.Queue()
        self.normal_queue = queue.Queue()
        self.low_queue = queue.Queue()
        
        self.tasks: Dict[str, Task] = {}
        self.task_lock = threading.RLock()
        
        self.workers: List[threading.Thread] = []
        self.running = True
        self.max_workers = 3
        
        self._start_workers()
        
        logger.info(f"TaskManager初始化完成，工作线程数: {self.max_workers}")
    
    def _start_workers(self):
        for i in range(self.max_workers):
            worker = threading.Thread(
                target=self._worker_loop,
                name=f"TaskWorker-{i}",
                daemon=True
            )
            worker.start()
            self.workers.append(worker)
    
    def _worker_loop(self):
        thread_name = threading.current_thread().name
        
        while self.running:
            try:
                task_info = self._get_next_task()
                if task_info is None:
                    time.sleep(0.1)
                    continue
                
                task_name, task_func = task_info
                
                with self.task_lock:
                    if task_name in self.tasks:
                        self.tasks[task_name].status = "running"
                        self.tasks[task_name].started_at = time.time()
                        logger.debug(f"任务 {task_name} 开始执行，线程: {thread_name}")
                
                try:
                    result = task_func()
                    with self.task_lock:
                        if task_name in self.tasks:
                            self.tasks[task_name].status = "completed"
                            self.tasks[task_name].completed_at = time.time()
                            self.tasks[task_name].result = result
                    logger.debug(f"任务完成: {task_name}")
                except Exception as e:
                    logger.error(f"任务执行失败: {task_name}, 错误: {e}")
                    with self.task_lock:
                        if task_name in self.tasks:
                            self.tasks[task_name].status = "failed"
                            self.tasks[task_name].error = str(e)
                    
            except Exception as e:
                logger.error(f"工作线程异常: {e}")
    
    def _get_next_task(self):
        try:
            try:
                return self.high_queue.get_nowait()
            except queue.Empty:
                pass
            
            try:
                return self.normal_queue.get_nowait()
            except queue.Empty:
                pass
            
            try:
                return self.low_queue.get_nowait()
            except queue.Empty:
                pass
            
            return None
        except Exception as e:
            logger.error(f"获取任务失败: {e}")
            return None
    
    def submit_task(self, name: str, func: Callable, 
                   priority: TaskPriority = TaskPriority.NORMAL) -> bool:
        with self.task_lock:
            # 如果任务存在，检查状态
            if name in self.tasks:
                task = self.tasks[name]
                # 如果任务正在运行，等待一会儿再检查
                if task.status == "running":
                    # 等待最多2秒看是否完成
                    for _ in range(20):
                        self.task_lock.release()
                        time.sleep(0.1)
                        self.task_lock.acquire()
                        if name not in self.tasks or self.tasks[name].status != "running":
                            break
                    
                    # 再次检查
                    if name in self.tasks and self.tasks[name].status == "running":
                        logger.warning(f"任务 {name} 正在运行中，无法提交")
                        return False
                
                # 任务已完成或失败，移除旧任务
                if name in self.tasks:
                    logger.debug(f"移除旧任务: {name}")
                    del self.tasks[name]
            
            # 创建新任务
            task = Task(name, func, priority)
            self.tasks[name] = task
            logger.info(f"📋 提交任务: {name}, 优先级: {priority}")
        
        task_item = (name, func)
        try:
            if priority == TaskPriority.HIGH or priority == TaskPriority.CRITICAL:
                self.high_queue.put_nowait(task_item)
            elif priority == TaskPriority.NORMAL:
                self.normal_queue.put_nowait(task_item)
            else:
                self.low_queue.put_nowait(task_item)
            return True
        except queue.Full:
            logger.error(f"任务队列已满: {name}")
            return False
    
    def get_task_status(self, name: str) -> Optional[str]:
        """获取任务状态"""
        with self.task_lock:
            task = self.tasks.get(name)
            status = task.status if task else None
            logger.debug(f"任务 {name} 状态: {status}")
            return status
    
    def wait_for_task(self, name: str, timeout: float = None) -> bool:
        """等待任务完成"""
        start_time = time.time()
        logger.debug(f"等待任务 {name} 完成，超时: {timeout}")
        
        while True:
            with self.task_lock:
                task = self.tasks.get(name)
                if not task:
                    logger.warning(f"任务 {name} 不存在")
                    return False
                if task.status in ["completed", "failed"]:
                    success = task.status == "completed"
                    logger.debug(f"任务 {name} 完成状态: {task.status}, 成功: {success}")
                    return success
            
            if timeout and (time.time() - start_time) > timeout:
                logger.warning(f"等待任务 {name} 超时")
                return False
            
            time.sleep(0.1)
    
    def cancel_task(self, name: str) -> bool:
        """取消任务"""
        with self.task_lock:
            task = self.tasks.get(name)
            if task and task.status == "pending":
                task.status = "cancelled"
                logger.info(f"任务已取消: {name}")
                return True
            logger.warning(f"无法取消任务 {name}，当前状态: {task.status if task else '不存在'}")
        return False
    
    def get_active_task_count(self) -> int:
        """获取活跃任务数量"""
        count = 0
        with self.task_lock:
            for task in self.tasks.values():
                if task.status in ["running", "pending"]:
                    count += 1
        logger.debug(f"当前活跃任务数: {count}")
        return count
    
    def shutdown(self):
        """关闭任务管理器"""
        logger.info("正在关闭任务管理器...")
        self.running = False
        for worker in self.workers:
            worker.join(timeout=2.0)
            logger.debug(f"工作线程 {worker.name} 已结束")
        with self.task_lock:
            task_count = len(self.tasks)
            self.tasks.clear()
            logger.debug(f"已清理 {task_count} 个任务")
        logger.info("任务管理器已关闭")


task_manager = TaskManager()