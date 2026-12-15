#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
指纹验证服务 - 简化版
"""
import time
import signal
import sys
import traceback
from fingerprint_service import get_fingerprint_service
from timer_manager import timer_manager
from device import device
from config_manager import config_mgr
from logger import get_child_logger, setup_logger

# 初始化日志
setup_logger('FINGERPRINT-SERVICE')
logger = get_child_logger('sample_use')

# 全局服务实例
fp_service = None
running = True


def on_verification_success(fp_id, user_info):
    """指纹验证成功的回调函数 - 显示职员ID、姓名和指纹ID"""
    timestamp = time.strftime('%H:%M:%S')
    
    if user_info:
        # 有关联职员
        employee_id = user_info.get('employeeId', '未知')
        employee_name = user_info.get('employeeName', '未知')
        print(f"[{timestamp}] ✅ 指纹ID:{fp_id} 职员ID:{employee_id} 姓名:{employee_name}")
        logger.info(f"验证成功: 指纹ID={fp_id}, 职员ID={employee_id}, 姓名={employee_name}")
    else:
        # 未关联职员
        print(f"[{timestamp}] ⚠️ 指纹ID:{fp_id} 职员ID:未关联 姓名:未关联")
        logger.info(f"验证成功: 指纹ID={fp_id} (未关联职员)")


def signal_handler(sig, frame):
    """信号处理函数"""
    global running
    print("\n\n正在停止指纹验证服务...")
    logger.info(f"收到信号 {sig}，准备退出...")
    running = False


class SystemExitHandler:
    """系统退出处理器"""
    
    @staticmethod
    def cleanup():
        """清理所有资源"""
        logger.info("开始清理系统资源...")
        
        # 停止指纹服务
        if fp_service:
            logger.info("正在停止指纹服务...")
            fp_service.stop()
        
        # 取消所有定时器
        logger.info("正在取消定时器...")
        timer_manager.cancel_all_timers()
        
        # 关闭设备
        logger.info("正在关闭设备...")
        device.close_device()
        
        logger.info("系统资源清理完成")


def global_exception_handler(exc_type, exc_value, exc_traceback):
    """全局异常处理器"""
    if issubclass(exc_type, KeyboardInterrupt):
        return
    
    logger.critical("未捕获的异常", exc_info=(exc_type, exc_value, exc_traceback))
    
    error_msg = f"服务发生严重错误: {exc_value}\n请查看日志文件获取详细信息。"
    print(f"\n❌ {error_msg}", file=sys.stderr)
    
    SystemExitHandler.cleanup()
    sys.exit(1)


def run():
    """
    主运行函数 - 启动指纹验证服务
    """
    global fp_service, running
    
    print("=" * 60)
    print("指纹验证服务")
    print("=" * 60)
    logger.info("=" * 60)
    logger.info("指纹验证服务启动")
    logger.info("=" * 60)
    
    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 设置全局异常处理
    sys.excepthook = global_exception_handler
    
    try:
        # 获取服务实例
        fp_service = get_fingerprint_service(on_verification_success)
        
        # 启动服务（默认预热缓冲区）
        print("正在启动指纹验证服务...")
        logger.info("正在启动指纹验证服务...")
        
        if fp_service.start(warmup_buffer=True):
            print("✅ 服务已启动，请按手指进行验证")
            print("按 Ctrl+C 停止服务\n")
            logger.info("服务已启动成功")
            
            # 保持运行
            try:
                while running:
                    time.sleep(1)
            except KeyboardInterrupt:
                logger.info("收到键盘中断信号")
                print("\n程序被用户中断")
        
        else:
            print("❌ 服务启动失败")
            logger.error("服务启动失败")
            sys.exit(1)
            
    except Exception as e:
        logger.critical(f"服务运行异常: {e}")
        logger.critical(traceback.format_exc())
        print(f"\n❌ 服务运行异常: {e}")
        
    finally:
        # 清理资源
        SystemExitHandler.cleanup()
        print("\n服务已退出")
        print("=" * 60)
        logger.info("服务已退出")
        logger.info("=" * 60)


if __name__ == "__main__":
    run()