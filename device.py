# device.py
"""
设备操作层 - 负责指纹设备的底层操作
"""
import os
import time
from typing import Optional, Tuple, List, Dict, Callable

from fpsdk import Fpsdk
from fpsdk import constants
from logger import get_child_logger
from text_queue import get_text_queue
import threading

logger = get_child_logger('device')

# 全局变量
deviceHandle = 0
bufHandle = 0
FP_DIR = "fp"

# 获取文本队列实例
_text_queue = get_text_queue()


def _show_message(msg: str):
    """显示消息到GUI"""
    _text_queue.put(f"{msg}\n")


def _save_to_file(filepath: str, data: bytearray, length: int):
    """保存数据到文件"""
    with open(filepath, 'wb') as f:
        f.write(bytes(data[:length]))


class Device:
    """指纹设备操作类 - 底层设备操作"""
    
    # 状态消息映射
    ENROLL_MESSAGES = {
        constants.RT_NEED_FIRST_SWEEP: "第一次登记，请按手指",
        constants.RT_NEED_SECOND_SWEEP: "第二次登记，请按手指",
        constants.RT_NEED_THIRD_SWEEP: "第三次登记，请按手指",
        constants.RT_NEED_RELEASE_FINGER: "请离开手指",
        constants.RT_BAD_QUALITY: "指纹质量差，请重试"
    }
    
    IDENTIFY_MESSAGES = {
        constants.RT_NEED_FIRST_SWEEP: "请按手指",
        constants.RT_NEED_RELEASE_FINGER: "请离开手指",
        constants.RT_BAD_QUALITY: "指纹质量差，请重试"
    }

    def __init__(self):
        global deviceHandle, bufHandle, FP_DIR
        
        self.device_handle = deviceHandle
        self.buf_handle = bufHandle
        self.fp_dir = FP_DIR
        self.is_connected = False  # 连接状态标志
        
        # 缓冲区状态跟踪
        self.buffer_loaded = False  # 缓冲区是否已加载
        self.buffer_file_count = 0  # 缓冲区中的文件数量
        self.buffer_file_list = []  # 记录已加载的文件列表

        # ========== 设备操作锁 ==========
        self._device_lock = threading.Lock()
        
        # ========== 先获取当前设备类型，再设置 ==========
        import platform
        is_windows = platform.system().lower() == 'windows'
        
        # 获取当前设备类型
        current_type = Fpsdk.get_device_type()
        logger.info(f"当前设备类型: {current_type} (0=SCSI, 1=SERIAL)")
        
        # 根据平台设置设备类型
        if is_windows:
            # if current_type != constants.DEVICE_SCSI:
            #     Fpsdk.set_device_type(constants.DEVICE_SCSI)
            #     logger.info("设备类型设置为: SCSI (Windows)")
            # else:
            #     logger.info("设备类型已经是 SCSI")
            # _show_message("设备类型: SCSI (Windows)")
            Fpsdk.set_device_type(constants.DEVICE_SERIAL)
            _show_message("Setting设备类型: Serial (Windows)")

        else:
            if current_type != constants.DEVICE_SERIAL:
                Fpsdk.set_device_type(constants.DEVICE_SERIAL)
                logger.info("设备类型设置为: 串口 (Linux)")
            else:
                logger.info("设备类型已经是串口")
            _show_message("设备类型: 串口 (Linux)")
        
        # 检查设备数量
        device_count = Fpsdk.device_count()
        logger.info(f"检测到指纹设备数量: {device_count}")
        _show_message(f"检测到指纹设备数量: {device_count}")
        
        if device_count == 0:
            logger.warning("未检测到指纹设备，请检查设备连接和驱动")
            _show_message("⚠️ 未检测到指纹设备，请检查设备连接和驱动")
        
        os.makedirs(self.fp_dir, exist_ok=True)
        
        _show_message("Device初始化完成")
        logger.info("Device初始化完成")

    @staticmethod
    def get_device_uid(device_handle: int) -> str:
        """获取设备UID"""
        sn = Fpsdk.get_device_sn(device_handle)
        _show_message(f"设备UID: {sn}")
        logger.info(f"设备UID: {sn}")
        return sn

    def open_device(self) -> bool:
        """打开指纹设备 - 如果已连接则直接返回"""
        global deviceHandle
        # ========== 使用锁确保线程安全 ==========
        with self._device_lock:
            if self.is_connected and deviceHandle != 0:
                logger.debug("设备已连接，无需重复打开")
                return True
            
            # 先检查设备数量
            device_count = Fpsdk.device_count()
            logger.info(f"打开设备前检测到设备数量: {device_count}")
            
            if device_count == 0:
                logger.error("没有检测到指纹设备")
                _show_message("❌ 没有检测到指纹设备，请检查设备连接", True)
                self.is_connected = False
                return False
                
            deviceHandle = Fpsdk.open_device(-1)
            logger.info(f"Device open, return handle: {deviceHandle}")
            _show_message(f"设备连接，句柄: {deviceHandle}")
            
            if deviceHandle == 0:
                logger.error("设备连接失败，句柄为0")
                _show_message("❌ 设备连接失败，句柄为0", True)
                self.is_connected = False
                return False
            
            self.device_handle = deviceHandle
            self.is_connected = True
            
            # 尝试获取设备UID验证连接
            try:
                sn = self.get_device_uid(deviceHandle)
                logger.info(f"设备连接成功，UID: {sn}")
                _show_message(f"✅ 设备连接成功，UID: {sn}")
            except Exception as e:
                logger.error(f"获取设备UID失败: {e}")
                _show_message(f"⚠️ 设备连接但获取UID失败: {e}", True)
            
            return True

    def close_device(self):
        """关闭指纹设备 - 由用户显式调用时才关闭"""
        global deviceHandle, bufHandle
        
        # ========== 使用锁确保线程安全 ==========
        with self._device_lock:
            if deviceHandle != 0:
                try:
                    Fpsdk.close_device(deviceHandle)
                    logger.info("设备已关闭")
                except Exception as e:
                    logger.error(f"关闭设备失败: {e}")
                finally:
                    deviceHandle = 0
            
            if bufHandle != 0:
                try:
                    Fpsdk.buf_free(bufHandle)
                    logger.info("缓冲区已释放")
                except Exception as e:
                    logger.error(f"释放缓冲区失败: {e}")
                finally:
                    bufHandle = 0
            
            self.device_handle = 0
            self.buf_handle = 0
            self.is_connected = False
            self.buffer_loaded = False  # 重置缓冲区状态
            
            _show_message("设备已关闭")

    def ensure_device_open(self) -> bool:
        """确保设备已打开 - 内部使用，不关闭"""
        if not self.is_connected or self.device_handle == 0:
            return self.open_device()
        return True

    # 缓冲区管理方法
    
    def ensure_buffer_loaded(self) -> bool:
        """确保缓冲区已加载，只在必要时重新加载"""
        global bufHandle, FP_DIR
        
        # 获取当前文件列表
        current_files = []
        for filename in os.listdir(FP_DIR):
            if filename.isdigit():
                current_files.append(int(filename))
        current_files.sort()
        
        # 检查是否需要重新加载
        need_reload = False
        if not self.buffer_loaded:
            need_reload = True
            _show_message("🔄 缓冲区未加载，准备加载...")
        elif self.buffer_file_count != len(current_files):
            need_reload = True
            _show_message(f"🔄 文件数量变化 ({self.buffer_file_count} -> {len(current_files)})，重新加载缓冲区...")
        elif self.buffer_file_list != current_files:
            need_reload = True
            _show_message("🔄 文件列表变化，重新加载缓冲区...")
        
        if not need_reload:
            logger.debug("缓冲区已是最新，无需重新加载")
            return True
        
        # 重新加载缓冲区
        return self._reload_buffer(current_files)
    
    # ===========================================================================
    #  清空缓冲区
    # ===========================================================================
    def clear_buffer(self) -> bool:
        """清空缓冲区"""
        global bufHandle
        
        with self._device_lock:
            if bufHandle != 0:
                Fpsdk.buf_free(bufHandle)
                bufHandle = 0
                logger.info("缓冲区已清空")
                _show_message("✅ 缓冲区已清空")
            
            self.buffer_loaded = False
            self.buffer_file_count = 0
            self.buffer_file_list = []
            return True
    
    def _reload_buffer(self, file_ids: List[int]) -> bool:
        """重新加载缓冲区"""
        global bufHandle, FP_DIR
        
        # 释放原有缓冲区
        if bufHandle != 0:
            Fpsdk.buf_free(bufHandle)
            bufHandle = 0
        
        # 创建新缓冲区
        bufHandle = Fpsdk.buf_create()
        if bufHandle == 0:
            logger.error("创建指纹缓存区失败")
            self.buffer_loaded = False
            _show_message("❌ 创建指纹缓存区失败")
            return False
        
        if len(file_ids) == 0:
            logger.warning("没有找到任何指纹模板")
            self.buffer_loaded = True
            self.buffer_file_count = 0
            self.buffer_file_list = []
            _show_message("📂 没有找到任何指纹模板")
            return True
        
        _show_message(f"📂 正在加载 {len(file_ids)} 个指纹模板到缓冲区...")
        
        loaded = 0
        for fp_id in file_ids:
            file_path = os.path.join(FP_DIR, str(fp_id))
            try:
                with open(file_path, "rb") as f:
                    raw_data = f.read()

                if len(raw_data) != constants.FP_TEMPLATE_SIZE:
                    logger.warning(f"跳过异常模板: id={fp_id}, 长度={len(raw_data)}")
                    continue

                template_buffer = bytearray(constants.FP_TEMPLATE_SIZE)
                template_buffer[:] = raw_data
                ret = Fpsdk.buf_add(bufHandle, fp_id, template_buffer, constants.FP_TEMPLATE_SIZE)
                if ret == constants.RT_SUCCESS:
                    loaded += 1
                else:
                    logger.error(f"加载模板失败: id={fp_id}")
            except Exception as e:
                logger.error(f"读取模板文件失败: {e}")
        
        count = Fpsdk.buf_count(bufHandle)
        logger.info(f"缓冲区加载完成，共有 {count} 枚指纹")
        _show_message(f"缓冲区加载完成，共有 {count} 枚指纹")
        
        self.buffer_loaded = True
        self.buffer_file_count = len(file_ids)
        self.buffer_file_list = file_ids.copy()
        
        return count > 0
    
    def mark_buffer_dirty(self):
        """标记缓冲区需要重新加载"""
        self.buffer_loaded = False
        logger.debug("缓冲区标记为脏，下次识别将重新加载")
        _show_message("🔄 缓冲区标记为需要更新")
    
    def warmup_buffer(self) -> bool:
        """预热缓冲区 - 程序启动时调用"""
        if not self.ensure_device_open():
            _show_message("❌ 设备未连接，无法预热缓冲区")
            return False
        
        current_files = []
        for filename in os.listdir(self.fp_dir):
            if filename.isdigit():
                current_files.append(int(filename))
        current_files.sort()
        
        if len(current_files) == 0:
            _show_message("📂 没有指纹模板需要预热")
            return True
        
        _show_message("🔥 开始预热缓冲区...")
        result = self._reload_buffer(current_files)
        if result:
            _show_message("✅ 缓冲区预热完成")
        else:
            _show_message("❌ 缓冲区预热失败")
        return result
    
    def enroll_fingerprint(self, fingerprint_id: int, 
                          progress_callback: Callable = None) -> Tuple[bool, str]:
        """
        登记指纹
        返回: (success, message)
        """
        global deviceHandle, FP_DIR
        
        try:
            if not self.ensure_device_open():
                _show_message("❌ 无法打开指纹设备")  
                return False, "无法打开指纹设备"

            template_buffer = bytearray(constants.FP_TEMPLATE_SIZE)
            template_len = [0]

            last_state = None
            _show_message(f"📝 开始登记指纹 ID={fingerprint_id}")  

            while True:
                state_code = Fpsdk.enroll(deviceHandle, template_buffer, template_len)
                
                if state_code != last_state:
                    if state_code in self.ENROLL_MESSAGES:
                        msg = self.ENROLL_MESSAGES[state_code]
                        _show_message(f"👉 {msg}") 
                        if progress_callback:
                            progress_callback(state_code, msg)
                    last_state = state_code

                if state_code == constants.RT_SUCCESS:
                    save_path = os.path.join(FP_DIR, str(fingerprint_id))
                    _save_to_file(save_path, template_buffer, template_len[0])
                    logger.info(f"已保存指纹模板: {save_path}, 长度: {template_len[0]}")
                    _show_message(f"✅ 指纹模板已保存: {fingerprint_id}")
                    
                    # 登记成功后标记缓冲区为脏
                    self.mark_buffer_dirty()
                    
                    return True, "登记成功"
                    
                elif state_code == constants.RT_FP_CANCEL:
                    _show_message("❌ 登记已取消")  
                    return False, "登记已取消"
                elif state_code == constants.RT_FAIL:
                    _show_message("❌ 登记失败")  
                    return False, "登记失败"
                
        except Exception as e:
            logger.error(f"登记指纹异常: {e}")
            _show_message(f"❌ 登记异常: {e}")  
            return False, str(e)

    def identify_fingerprint(self, use_buffer: bool = True) -> Tuple[bool, Optional[int], int, str]:
        """
        识别指纹
        参数:
            use_buffer: True使用缓存区快速识别，False使用遍历文件匹配
        返回: (success, fp_id, score, message)
        """
        global deviceHandle, bufHandle, FP_DIR
        
        try:
            if not self.ensure_device_open():
                return False, None, 0, "无法打开指纹设备"

            if use_buffer:
                return self._identify_with_buffer()
            else:
                return self._identify_with_match()
                
        except Exception as e:
            logger.error(f"识别指纹异常: {e}")
            return False, None, 0, str(e)

    def _identify_with_buffer(self) -> Tuple[bool, Optional[int], int, str]:
        """使用缓存区快速识别 - 优化版"""
        global deviceHandle, FP_DIR
        
        if not self.ensure_buffer_loaded():
            return False, None, 0, "缓冲区加载失败"

        _show_message("👉 请按手指进行识别...")

        feature_buffer = bytearray(constants.FP_TEMPLATE_SIZE)
        feature_len = [0]
        
        last_state = None

        while True:
            state_code = Fpsdk.get_feature(deviceHandle, feature_buffer, feature_len)
            
            if state_code != last_state:
                if state_code in self.IDENTIFY_MESSAGES:
                    _show_message(f"👉 {self.IDENTIFY_MESSAGES[state_code]}")
                last_state = state_code

            if state_code == constants.RT_SUCCESS:
                _show_message("✅ 获取指纹特征成功，正在匹配...")
                fp_id = [0]
                score = [0]
                ret = Fpsdk.buf_identify(bufHandle, feature_buffer, feature_len[0], fp_id, score)
                
                if ret == constants.RT_SUCCESS:
                    logger.info(f"匹配成功: ID={fp_id[0]}")
                    return True, fp_id[0], score[0], "匹配成功"
                else:
                    logger.info("未匹配到已登记指纹")
                    _show_message("❌ 未匹配到已登记指纹")
                    return False, None, 0, "未匹配到已登记指纹"
                    
            elif state_code == constants.RT_FP_CANCEL:
                _show_message("❌ 识别已取消")
                return False, None, 0, "识别已取消"
            elif state_code == constants.RT_FAIL:
                _show_message("❌ 识别失败")
                return False, None, 0, "识别失败"

    def _identify_with_match(self) -> Tuple[bool, Optional[int], int, str]:
        """使用遍历文件匹配识别"""
        global deviceHandle, FP_DIR
        
        fp_list = []
        for filename in os.listdir(FP_DIR):
            if filename.isdigit():
                fp_list.append(int(filename))
        fp_list.sort()

        if len(fp_list) == 0:
            return False, None, 0, "没有找到任何指纹模板"

        _show_message(f"📂 开始遍历识别 ({len(fp_list)} 枚指纹)，请按手指...")

        feature_buffer = bytearray(constants.FP_TEMPLATE_SIZE)
        feature_len = [0]
        
        last_state = None

        while True:
            state_code = Fpsdk.get_feature(deviceHandle, feature_buffer, feature_len)
            
            if state_code != last_state:
                if state_code in self.IDENTIFY_MESSAGES:
                    _show_message(f"👉 {self.IDENTIFY_MESSAGES[state_code]}")
                last_state = state_code

            if state_code == constants.RT_SUCCESS:
                _show_message("✅ 获取指纹特征成功，正在匹配...")
                best_match = None
                best_score = 0
                
                for fp_id in fp_list:
                    try:
                        file_path = os.path.join(FP_DIR, str(fp_id))
                        with open(file_path, 'rb') as f:
                            template_data = f.read()
                        
                        if len(template_data) != constants.FP_TEMPLATE_SIZE:
                            continue
                        
                        template_buffer = bytearray(constants.FP_TEMPLATE_SIZE)
                        template_buffer[:] = template_data
                        
                        score = [0]
                        ret = Fpsdk.match(template_buffer, feature_buffer, score)
                        
                        if ret == constants.RT_SUCCESS and score[0] > best_score:
                            best_score = score[0]
                            best_match = fp_id
                            
                    except Exception as e:
                        logger.error(f"读取模板文件失败: {e}")
                        continue
                
                if best_match:
                    logger.info(f"匹配成功: ID={best_match}")
                    _show_message(f"✅ 匹配成功!")
                    return True, best_match, best_score, "匹配成功"
                else:
                    logger.info("未匹配到已登记指纹")
                    _show_message("❌ 未匹配到已登记指纹")
                    return False, None, 0, "未匹配到已登记指纹"
                    
            elif state_code == constants.RT_FP_CANCEL:
                _show_message("❌ 识别已取消")
                return False, None, 0, "识别已取消"
            elif state_code == constants.RT_FAIL:
                _show_message("❌ 识别失败")
                return False, None, 0, "识别失败"

    def get_fingerprint_list(self) -> List[int]:
        """获取所有指纹ID列表"""
        result = []
        try:
            if os.path.isdir(self.fp_dir):
                for filename in os.listdir(self.fp_dir):
                    if filename.isdigit():
                        result.append(int(filename))
            result.sort()
            logger.info(f"获取指纹列表成功，共 {len(result)} 枚指纹")
            _show_message(f"📋 获取指纹列表成功，共 {len(result)} 枚指纹")
        except Exception as e:
            logger.error(f"获取指纹列表异常: {e}")
            _show_message(f"❌ 获取指纹列表异常: {e}")
        return result

    # ===========================================================================
    #  批量写入指纹文件
    # ===========================================================================
    def write_fingerprint_file(self, fingerprint_id: int, feature_data: bytes) -> Tuple[bool, str]:
        """写入指纹特征文件"""
        try:
            file_path = os.path.join(self.fp_dir, str(fingerprint_id))
            with open(file_path, 'wb') as f:
                f.write(feature_data)
            logger.info(f"已写入指纹文件: {file_path}")
            return True, "写入成功"
        except Exception as e:
            logger.error(f"写入指纹文件失败: {e}")
            return False, str(e)
    
    # ===========================================================================
    #  清空fp文件夹
    # ===========================================================================
    def clear_fp_folder(self) -> Tuple[bool, str]:
        """清空fp文件夹下的所有文件"""
        try:
            if os.path.isdir(self.fp_dir):
                for filename in os.listdir(self.fp_dir):
                    file_path = os.path.join(self.fp_dir, filename)
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                logger.info("fp文件夹已清空")
                _show_message("✅ fp文件夹已清空")
                return True, "清空成功"
            return True, "文件夹不存在"
        except Exception as e:
            logger.error(f"清空fp文件夹失败: {e}")
            return False, str(e)

    def delete_fingerprint(self, fingerprint_id: int) -> Tuple[bool, str]:
        """删除指纹"""
        global bufHandle
        
        logger.info(f"开始删除指纹 ID={fingerprint_id}")
        _show_message(f"🗑️ 开始删除指纹 ID={fingerprint_id}")
        
        if bufHandle != 0:
            Fpsdk.buf_del(bufHandle, fingerprint_id)
        
        file_path = os.path.join(self.fp_dir, str(fingerprint_id))
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"已删除指纹文件: {file_path}")
            _show_message(f"✅ 已删除指纹文件: {fingerprint_id}")
            
            # 删除成功后标记缓冲区为脏
            self.mark_buffer_dirty()
            
            return True, f"指纹 {fingerprint_id} 已删除"
        else:
            logger.warning(f"指纹文件不存在: {file_path}")
            _show_message(f"❌ 指纹文件不存在: {fingerprint_id}")
            return False, f"指纹 {fingerprint_id} 不存在"


# 创建全局实例
device = Device()