#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
指纹验证服务模块 - 纯后台服务模式
可作为其他项目的子模块使用
"""
import os
import time
import threading
import atexit
from datetime import datetime
from typing import Optional, Callable, Dict, Any
from database import db_manager

from logger import setup_logger, get_child_logger

# 设置日志
setup_logger('FP-SERVICE')
logger = get_child_logger('fingerprint_service')

# 导入原有模块
from config_manager import config_mgr
from device import device
from task_manager import task_manager


class FingerprintVerificationService:
    """指纹验证服务类 - 纯后台服务模式"""
    
    def __init__(self, callback: Optional[Callable[[int, Dict[str, Any]], None]] = None):
        """
        初始化指纹验证服务
        
        参数:
            callback: 验证成功时的回调函数，参数为 (fingerprint_id, user_info)
                      user_info包含 employeeId 和 employeeName
        """
        self.callback = callback
        self.service_thread: Optional[threading.Thread] = None
        self.service_running = False
        self.service_lock = threading.Lock()
        
        # 服务状态
        self.is_running = False
        self.last_verify_time: Optional[datetime] = None
        self.verify_count = 0
        self.failure_count = 0
        
        # 创建必要的目录
        os.makedirs("fp", exist_ok=True)
        os.makedirs("fbmp", exist_ok=True)
        
        # 注册退出清理
        atexit.register(self.cleanup)
        
        logger.info("指纹验证服务初始化完成")
    
    def start(self, warmup_buffer: bool = True) -> bool:
        """
        启动指纹验证服务
        
        参数:
            warmup_buffer: 是否预热缓冲区
        
        返回:
            bool: 是否成功启动
        """
        with self.service_lock:
            if self.is_running:
                logger.warning("指纹验证服务已在运行")
                return False
            
            logger.info("正在启动指纹验证服务...")
            
            # 连接设备
            if not device.open_device():
                logger.error("无法连接指纹设备，服务启动失败")
                return False
            
            # 预热缓冲区
            if warmup_buffer:
                logger.info("预热指纹缓冲区...")
                device.warmup_buffer()
            
            self.service_running = True
            self.is_running = True
            
            # 启动服务线程
            self.service_thread = threading.Thread(
                target=self._service_loop,
                name="FingerprintService",
                daemon=True
            )
            self.service_thread.start()
            
            logger.info("✅ 指纹验证服务已启动")
            return True
    
    def stop(self):
        """停止指纹验证服务"""
        with self.service_lock:
            if not self.is_running:
                logger.warning("指纹验证服务未运行")
                return
            
            logger.info("正在停止指纹验证服务...")
            self.service_running = False
            self.is_running = False
            
            if self.service_thread:
                self.service_thread.join(timeout=3.0)
                self.service_thread = None
            
            logger.info("✅ 指纹验证服务已停止")
    
    def restart(self) -> bool:
        """重启指纹验证服务"""
        self.stop()
        time.sleep(1)
        return self.start()
    
    def _service_loop(self):
        """服务主循环 - 持续等待指纹验证"""
        logger.info("指纹验证服务循环开始")
        
        consecutive_failures = 0
        
        while self.service_running:
            try:
                # 使用缓冲区识别
                success, fp_id, score, msg = device.identify_fingerprint(use_buffer=True)
                
                if success and fp_id:
                    consecutive_failures = 0
                    self.verify_count += 1
                    self.last_verify_time = datetime.now()
                    
                    # 查询职员信息
                    user_info = config_mgr.get_mapping_by_fingerprint(fp_id)
                    
                    # 记录日志
                    if user_info:
                        log_msg = (f"✅ 验证通过 - ID:{fp_id} "
                                   f"职员:{user_info['employeeId']} 姓名:{user_info['employeeName']}")
                    else:
                        log_msg = f"✅ 验证通过 - ID:{fp_id} (未关联职员)"
                    
                    logger.info(log_msg)
                    
                    # 调用回调函数
                    if self.callback:
                        try:
                            self.callback(fp_id, user_info or {})
                        except Exception as e:
                            logger.error(f"回调函数执行失败: {e}")
                    
                else:
                    consecutive_failures += 1
                    self.failure_count += 1
                    
                    # 只在连续失败时记录，避免刷屏
                    if consecutive_failures % 10 == 1:  # 每10次失败记录一次
                        logger.debug(f"等待指纹验证... (连续失败{consecutive_failures}次)")
                
                # 短暂休眠，避免CPU占用过高
                time.sleep(0.1)
                
            except Exception as e:
                logger.error(f"服务模式异常: {e}")
                time.sleep(1)  # 异常后等待1秒再继续
        
        logger.info("指纹验证服务循环结束")
    
    def get_status(self) -> Dict[str, Any]:
        """获取服务状态"""
        return {
            "running": self.is_running,
            "verify_count": self.verify_count,
            "failure_count": self.failure_count,
            "last_verify_time": self.last_verify_time.strftime("%Y-%m-%d %H:%M:%S") if self.last_verify_time else None,
            "device_connected": device.is_connected,
            "buffer_loaded": device.buffer_loaded,
            "buffer_file_count": device.buffer_file_count
        }
    
    def cleanup(self):
        """清理资源"""
        logger.info("清理指纹验证服务资源...")
        self.stop()
        task_manager.shutdown()
        device.close_device()
        logger.info("指纹验证服务资源清理完成")

    

    def download_all_from_db(self, confirm: bool = True) -> bool:
        """
        从数据库下载所有指纹 - 纯文本版
        
        参数:
            confirm: 是否要求确认
        
        返回:
            bool: 下载是否成功
        """
        print("\n" + "=" * 70)
        print("📥 从数据库下载指纹")
        print("=" * 70)
        
        # 查询数据库获取所有指纹记录
        records = db_manager.get_all_fingerprints()
        
        if not records:
            print("❌ 数据库中没有指纹记录")
            return False
        
        # 显示指纹列表
        print(f"\n📊 数据库中共有 {len(records)} 枚指纹")
        
        # 统计有姓名的数量
        with_name_count = sum(1 for r in records if r.get('employee_name'))
        if with_name_count > 0:
            print(f"👤 其中 {with_name_count} 枚已关联职员")
        
        print("\n" + "-" * 70)
        print(f"{'序号':<6} {'指纹ID':<10} {'职员ID':<20} {'姓名':<20}")
        print("-" * 70)
        
        for i, record in enumerate(records, 1):
            fp_id = record['fingerprint_id']
            card_no = str(record['card_no'])
            employee_name = record.get('employee_name', '') or '未关联'
            print(f"{i:<6} {fp_id:<10} {card_no:<20} {employee_name:<20}")
        
        print("-" * 70)
        
        # 确认下载
        if confirm:
            print(f"\n⚠️  注意：下载将清空本地所有指纹和配置！")
            user_input = input(f"确定要下载全部 {len(records)} 枚指纹吗？(y/N): ").strip().lower()
            if user_input not in ['y', 'yes']:
                print("❌ 下载已取消")
                return False
        
        # 执行下载
        print("\n" + "=" * 70)
        print(f"📥 开始从数据库下载指纹 (共 {len(records)} 枚)...")
        print("=" * 70)
        
        # 1. 清空本地fp文件夹
        print("🗑️ 步骤1: 清空本地fp文件夹...")
        success, msg = device.clear_fp_folder()
        if not success:
            print(f"❌ 清空fp文件夹失败: {msg}")
            return False
        print("✅ fp文件夹已清空")
        
        # 2. 清空配置文件
        print("🗑️ 步骤2: 清空指纹配置文件...")
        config_mgr.clear_all_mappings()
        print("✅ 配置文件已清空")
        
        # 3. 写入指纹文件和配置
        print("📝 步骤3: 写入指纹文件和配置...")
        
        success_count = 0
        fail_count = 0
        mappings_to_save = []
        
        for record in records:
            fp_id = record['fingerprint_id']
            card_no = str(record['card_no'])
            feature = record['feature']
            employee_name = record.get('employee_name', card_no) or card_no
            
            logger.info(f"准备写入: fp_id={fp_id}, card_no='{card_no}', 长度={len(card_no)}")
            
            success, msg = device.write_fingerprint_file(fp_id, feature)
            if success:
                success_count += 1
                mappings_to_save.append({
                    "employeeId": card_no,
                    "employeeName": str(employee_name),
                    "fingerprintId": fp_id
                })
                print(f"  ✅ 写入成功: ID={fp_id}, 职员={card_no}, 姓名={employee_name}")
            else:
                fail_count += 1
                print(f"  ❌ 写入失败: ID={fp_id}, {msg}")
        
        # 4. 保存映射配置
        if mappings_to_save:
            print("📝 步骤4: 保存映射配置...")
            if config_mgr.add_mappings_batch(mappings_to_save):
                print(f"✅ 保存映射配置成功，共 {len(mappings_to_save)} 条")
            else:
                print("❌ 保存映射配置失败")
        
        # # 5. 清空并重新加载缓冲区
        # print("🔄 步骤5: 清空并重新加载缓冲区...")
        # device.clear_buffer()
        
        # if device.warmup_buffer():
        #     print("✅ 缓冲区重新加载完成")
        # else:
        #     print("⚠️ 缓冲区重新加载失败")
        
        # print("\n" + "=" * 70)
        # print(f"📥 下载完成: 成功 {success_count}, 失败 {fail_count}")
        # print("=" * 70)
        
        return fail_count == 0
    
    
    def upload_all_to_db(self, confirm: bool = True) -> bool:
        """
        上传本地所有指纹到数据库 - 纯文本版
        
        参数:
            confirm: 是否要求确认
        
        返回:
            bool: 上传是否成功
        """
        print("\n" + "=" * 70)
        print("📤 上传指纹到数据库")
        print("=" * 70)
        
        # 获取本地指纹列表
        fp_ids = device.get_fingerprint_list()
        if not fp_ids:
            print("📂 本地没有指纹模板")
            return False
        
        # 获取映射关系
        valid_mappings = config_mgr.get_valid_mappings()
        mappings_by_id = {m["fingerprintId"]: m for m in valid_mappings}
        
        print(f"\n📊 本地共有 {len(fp_ids)} 枚指纹")
        
        print("\n" + "-" * 70)
        print(f"{'序号':<6} {'指纹ID':<10} {'职员ID':<20} {'姓名':<20}")
        print("-" * 70)
        
        for i, fp_id in enumerate(fp_ids, 1):
            if fp_id in mappings_by_id:
                m = mappings_by_id[fp_id]
                card_no = m['employeeId']
                name = m['employeeName']
                print(f"{i:<6} {fp_id:<10} {card_no:<20} {name:<20}")
            else:
                print(f"{i:<6} {fp_id:<10} {'未关联':<20} {'未关联':<20}")
        
        print("-" * 70)
        
        # 确认上传
        if confirm:
            print(f"\n⚠️  注意：上传将同步到数据库（存在则更新）")
            user_input = input(f"确定要上传全部 {len(fp_ids)} 枚指纹吗？(y/N): ").strip().lower()
            if user_input not in ['y', 'yes']:
                print("❌ 上传已取消")
                return False
        
        print("\n" + "=" * 70)
        print(f"📤 开始上传指纹到数据库 (共 {len(fp_ids)} 枚)...")
        print("=" * 70)
        
        success_count = 0
        fail_count = 0
        
        for fp_id in fp_ids:
            feature_file = os.path.join("fp", str(fp_id))
            if not os.path.exists(feature_file):
                print(f"⚠️ 指纹文件不存在: {fp_id}")
                fail_count += 1
                continue
            
            try:
                with open(feature_file, 'rb') as f:
                    feature_data = f.read()
                
                if len(feature_data) != constants.FP_TEMPLATE_SIZE:
                    print(f"⚠️ 指纹文件大小异常: {fp_id}")
                    fail_count += 1
                    continue
                
                if fp_id in mappings_by_id:
                    card_no = mappings_by_id[fp_id]["employeeId"]
                else:
                    card_no = f"UNKNOWN_{fp_id}"
                    print(f"⚠️ 指纹ID {fp_id} 无映射关系，使用默认card_no: {card_no}")
                
                success, msg = db_manager.upsert_fingerprint(card_no, fp_id, feature_data)
                if success:
                    success_count += 1
                    print(f"  ✅ 上传成功: ID={fp_id}, 职员={card_no}")
                else:
                    fail_count += 1
                    print(f"  ❌ 上传失败: ID={fp_id}, {msg}")
                    
            except Exception as e:
                logger.error(f"上传指纹失败: {e}")
                fail_count += 1
                print(f"  ❌ 上传失败: ID={fp_id}, {e}")
        
        print("\n" + "=" * 70)
        print(f"📤 上传完成: 成功 {success_count}, 失败 {fail_count}")
        print("=" * 70)
        
        return fail_count == 0 
    
    
    def show_fingerprint_list(self):
        """显示本地指纹列表 - 纯文本版"""
        print("\n" + "=" * 70)
        print("📋 本地指纹列表")
        print("=" * 70)
        
        fp_ids = device.get_fingerprint_list()
        if not fp_ids:
            print("📂 没有找到任何指纹模板")
            return
        
        valid_mappings = config_mgr.get_valid_mappings()
        mappings = {}
        for m in valid_mappings:
            mappings[m["fingerprintId"]] = m
        
        print(f"\n📊 共 {len(fp_ids)} 枚指纹\n")
        print("-" * 70)
        print(f"{'指纹ID':<10} {'职员ID':<25} {'姓名':<20} {'状态':<10}")
        print("-" * 70)
        
        for fp_id in fp_ids:
            if fp_id in mappings:
                m = mappings[fp_id]
                print(f"{fp_id:<10} {m['employeeId']:<25} {m['employeeName']:<20} {'✅ 已关联':<10}")
            else:
                print(f"{fp_id:<10} {'-':<25} {'-':<20} {'❌ 未关联':<10}")
        
        print("-" * 70)
    
    def clear_all_fingerprints(self, confirm: bool = True) -> bool:
        """
        清空所有本地指纹 - 纯文本版
        
        参数:
            confirm: 是否要求确认
        
        返回:
            bool: 是否成功
        """
        print("\n" + "=" * 70)
        print("🗑️ 清空所有指纹")
        print("=" * 70)
        
        fp_ids = device.get_fingerprint_list()
        if not fp_ids:
            print("📂 本地没有指纹模板")
            return True
        
        print(f"\n📊 本地共有 {len(fp_ids)} 枚指纹")
        
        if confirm:
            print(f"\n⚠️  警告：此操作将永久删除所有指纹文件和配置！")
            user_input = input(f"确定要删除全部 {len(fp_ids)} 枚指纹吗？(y/N): ").strip().lower()
            if user_input not in ['y', 'yes']:
                print("❌ 删除已取消")
                return False
        
        print("\n" + "=" * 70)
        print("🗑️ 开始删除所有指纹...")
        print("=" * 70)
        
        # 1. 清空fp文件夹
        print("步骤1: 清空fp文件夹...")
        success, msg = device.clear_fp_folder()
        if success:
            print("✅ fp文件夹已清空")
        else:
            print(f"❌ 清空fp文件夹失败: {msg}")
            return False
        
        # 2. 清空配置文件
        print("步骤2: 清空指纹配置文件...")
        config_mgr.clear_all_mappings()
        print("✅ 配置文件已清空")
        
        # 3. 清空设备缓冲区
        print("步骤3: 清空设备缓冲区...")
        device.clear_buffer()
        print("✅ 设备缓冲区已清空")
        
        print("\n" + "=" * 70)
        print("✅ 删除所有指纹完成")
        print("=" * 70)
        
        return True


# 便捷函数：创建单例服务实例
_service_instance = None
_service_lock = threading.Lock()


def get_fingerprint_service(callback: Optional[Callable] = None) -> FingerprintVerificationService:
    """
    获取指纹验证服务单例
    
    参数:
        callback: 验证成功时的回调函数
    
    返回:
        FingerprintVerificationService实例
    """
    global _service_instance
    with _service_lock:
        if _service_instance is None:
            _service_instance = FingerprintVerificationService(callback)
        elif callback and _service_instance.callback is None:
            _service_instance.callback = callback
        return _service_instance


# 使用示例
if __name__ == "__main__":
    import sys
    
    def print_usage():
        print("""
指纹验证服务 - 命令行工具
使用方法:
    python fingerprint_service.py [命令]

命令:
    list        显示本地指纹列表
    download    从数据库下载所有指纹
    clear       清空所有本地指纹
    help        显示帮助信息
        """)
    
    service = get_fingerprint_service()
    
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(0)
    
    command = sys.argv[1].lower()
    
    if command == "list":
        service.show_fingerprint_list()
    elif command == "download":
        service.download_all_from_db(confirm=True)
    elif command == "upload":
        # 需要先连接设备才能获取指纹列表
        if service.connect_device():
            service.upload_all_to_db(confirm=True)
            service.close_device()
    elif command == "clear":
        service.clear_all_fingerprints(confirm=True)
    elif command == "help":
        print_usage()
    else:
        print(f"未知命令: {command}")
        print_usage()




    # # 简单的回调函数示例
    # def on_verify_success(fp_id, user_info):
    #     if user_info:
    #         print(f"[{datetime.now().strftime('%H:%M:%S')}] "
    #               f"员工 {user_info.get('employeeName')} (ID: {user_info.get('employeeId')}) 验证成功")
    #     else:
    #         print(f"[{datetime.now().strftime('%H:%M:%S')}] 指纹ID {fp_id} 验证成功 (未关联员工)")
    
    # # 启动服务
    # service = get_fingerprint_service(on_verify_success)
    # service.start()
    
    # print("指纹验证服务已启动，按 Ctrl+C 停止...")
    
    # try:
    #     # 保持主线程运行
    #     while True:
    #         time.sleep(1)
    # except KeyboardInterrupt:
    #     print("\n正在停止服务...")
    #     service.stop()
    #     print("服务已停止")