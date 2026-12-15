#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
指纹门禁系统主入口
"""
import signal
import sys
import traceback
import multiprocessing as mp
from gui import FingerprintGUI
from timer_manager import timer_manager
from platform_utils import platform_utils

from logger import get_child_logger

logger = get_child_logger('main')

logger.info("=" * 60)
logger.info("指纹门禁系统启动 - main")
logger.info("=" * 60)


def signal_handler(sig, frame):
    """信号处理函数"""
    logger.info(f"收到信号 {sig}，准备退出...")
    sys.exit(0)


class SystemExitHandler:
    """系统退出处理器"""
    
    @staticmethod
    def cleanup():
        """清理资源"""
        logger.info("开始清理系统资源...")
        timer_manager.cancel_all_timers()
        logger.info("系统资源清理完成")


def global_exception_handler(exc_type, exc_value, exc_traceback):
    """全局异常处理器"""
    if issubclass(exc_type, KeyboardInterrupt):
        return
    
    logger.critical("未捕获的异常", exc_info=(exc_type, exc_value, exc_traceback))
    
    error_msg = f"系统发生严重错误: {exc_value}\n请查看日志文件获取详细信息。"
    try:
        import tkinter.messagebox as messagebox
        messagebox.showerror("系统错误", error_msg)
    except:
        print(error_msg, file=sys.stderr)
    
    SystemExitHandler.cleanup()
    sys.exit(1)


def main():
    """主函数"""
    # ========== 跨平台进程启动设置 ==========
    if platform_utils.is_windows:
        try:
            # Windows 必须使用 spawn 方式启动多进程
            mp.set_start_method('spawn', force=True)
            logger.info("多进程启动方式设置为: spawn (Windows)")
        except RuntimeError:
            pass
    else:
        # Linux 可以使用 fork
        try:
            mp.set_start_method('fork', force=True)
            logger.info("多进程启动方式设置为: fork (Linux)")
        except RuntimeError:
            pass
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    sys.excepthook = global_exception_handler
    
    # ========== 跨平台显示平台信息 ==========
    print("\n" + "="*60)
    platform_info = platform_utils.get_platform_info()
    print(f"指纹门禁系统启动中...")
    print(f"平台: {platform_info['system']} / {platform_info['machine']}")
    print("="*60)
    
    gui = None
    
    try:
        logger.info("启动GUI...")
        gui = FingerprintGUI()
        gui.run()
        
    except KeyboardInterrupt:
        logger.info("收到键盘中断信号")
        print("\n程序被用户中断")
        
    except Exception as e:
        logger.critical(f"系统启动失败: {e}")
        logger.critical(traceback.format_exc())
        print(f"\n❌ 系统启动失败: {e}")
        
        try:
            import tkinter.messagebox as messagebox
            messagebox.showerror("启动失败", f"系统启动失败: {e}")
        except:
            pass
        
    finally:
        SystemExitHandler.cleanup()
        logger.info("系统已退出")
        print("\n系统已退出")
        print("="*60)


if __name__ == "__main__":
    main()