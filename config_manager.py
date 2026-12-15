# config_manager.py
"""
配置管理模块 - 负责指纹ID分配、映射关系存储
"""
import json
import os
import threading
import time
import copy
import shutil
from typing import Any, Dict, Optional, List

from logger import get_child_logger
from text_queue import get_text_queue
from platform_utils import platform_utils

logger = get_child_logger('ConfigManager')
_text_queue = get_text_queue()


def _show_message(msg: str, is_error: bool = False):
    """显示消息到GUI"""
    prefix = "❌ " if is_error else "✅ "
    _text_queue.put(f"{prefix}[Config] {msg}\n")


class ConfigManager:
    """配置管理器 - 单例模式，负责指纹ID分配和映射关系"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(ConfigManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._initialized = True
        self._fingerprint_config: Dict[str, Any] = {}
        self._fingerprint_file = 'fingerprint.json'
        self._fingerprint_backup = 'fingerprint_backup.json'
        self._save_lock = threading.RLock()
        
        # ID分配锁
        self._id_lock = threading.Lock()
        
        # 初始化时加载配置
        self.load_fingerprint_config()
        
        _show_message("配置管理器初始化完成")
    
    def load_fingerprint_config(self):
        """加载指纹配置"""
        try:
            if os.path.exists(self._fingerprint_file):
                with open(self._fingerprint_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self._fingerprint_config = config.get("fingerprint", {
                        "maxId": 1000,
                        "employeeMappings": []
                    })
                
                if self._fingerprint_config.get("maxId", 1000) < 1000:
                    self._fingerprint_config["maxId"] = 1000
                
                self._save_fingerprint_backup()
                
                mappings = self._fingerprint_config.get('employeeMappings', [])
                valid_mappings = [m for m in mappings if not m.get('employeeId', '').startswith('_RESERVED_')]
                logger.info(f"指纹配置加载成功，有效映射数量: {len(valid_mappings)}")
                _show_message(f"指纹配置加载成功，有效映射数量: {len(valid_mappings)}")
                
            else:
                self._create_default_fingerprint_config()
                
        except Exception as e:
            logger.error(f"加载指纹配置失败: {e}")
            _show_message(f"加载指纹配置失败: {e}", True)
            if os.path.exists(self._fingerprint_backup):
                try:
                    with open(self._fingerprint_backup, 'r', encoding='utf-8') as f:
                        self._fingerprint_config = json.load(f).get("fingerprint", {})
                    logger.info("从备份恢复指纹配置成功")
                    _show_message("从备份恢复指纹配置成功")
                except Exception as backup_e:
                    logger.error(f"从备份恢复失败: {backup_e}")
                    _show_message(f"从备份恢复失败: {backup_e}", True)
                    self._create_default_fingerprint_config()
            else:
                self._create_default_fingerprint_config()
    
    def _create_default_fingerprint_config(self):
        """创建默认指纹配置"""
        self._fingerprint_config = {
            "maxId": 1000,
            "employeeMappings": []
        }
        self.save_fingerprint_config()
        logger.info("创建默认指纹配置")
        _show_message("创建默认指纹配置")
    
    def _save_fingerprint_backup(self):
        """保存指纹配置备份"""
        try:
            backup_data = {"fingerprint": self._fingerprint_config}
            with open(self._fingerprint_backup, 'w', encoding='utf-8') as f:
                json.dump(backup_data, f, indent=4, ensure_ascii=False)
                f.flush()
                # ========== 跨平台文件同步 ==========
                if not platform_utils.is_windows:
                    os.fsync(f.fileno())
            logger.debug(f"备份保存成功: {self._fingerprint_backup}")
        except Exception as e:
            logger.error(f"保存备份失败: {e}")
            _show_message(f"保存备份失败: {e}", True)
    
    def save_fingerprint_config(self):
        """保存指纹配置"""
        with self._save_lock:
            temp_file = self._fingerprint_file + '.tmp'
            try:
                config_data = {"fingerprint": self._fingerprint_config}
                
                mapping_count = len(self._fingerprint_config.get('employeeMappings', []))
                logger.debug(f"正在保存指纹配置到 {self._fingerprint_file}")
                logger.debug(f"映射数量: {mapping_count}")
                
                # ========== 跨平台文件写入 ==========
                with open(temp_file, 'w', encoding='utf-8', newline=platform_utils.get_newline()) as f:
                    json.dump(config_data, f, indent=4, ensure_ascii=False)
                    f.flush()
                    # Windows 不支持 os.fsync，跳过
                    if not platform_utils.is_windows:
                        os.fsync(f.fileno())
                
                # 原子性重命名
                if os.path.exists(self._fingerprint_file):
                    os.remove(self._fingerprint_file)
                os.rename(temp_file, self._fingerprint_file)
                
                self._save_fingerprint_backup()
                
                if os.path.exists(self._fingerprint_file):
                    file_size = os.path.getsize(self._fingerprint_file)
                    logger.info(f"指纹配置保存成功到 {self._fingerprint_file}，文件大小: {file_size} 字节")
                    _show_message(f"指纹配置保存成功，文件大小: {file_size} 字节")
                else:
                    logger.error(f"文件保存后不存在: {self._fingerprint_file}")
                    _show_message(f"文件保存后不存在", True)
                return True
                
            except Exception as e:
                logger.error(f"保存指纹配置失败: {e}")
                _show_message(f"保存指纹配置失败: {e}", True)
                try:
                    if os.path.exists(self._fingerprint_backup):
                        shutil.copy2(self._fingerprint_backup, self._fingerprint_file)
                        with open(self._fingerprint_file, 'r', encoding='utf-8') as f:
                            config_data = json.load(f)
                            self._fingerprint_config = config_data.get("fingerprint", {})
                        logger.info("从备份恢复成功")
                        _show_message("从备份恢复成功")
                        return True
                except Exception as backup_e:
                    logger.error(f"从备份恢复失败: {backup_e}")
                    _show_message(f"从备份恢复失败: {backup_e}", True)
                return False
    
    # ===========================================================================
    # 批量添加映射（用于下载）
    # ===========================================================================
    def add_mappings_batch(self, mappings: List[Dict[str, Any]]) -> bool:
        """批量添加映射"""
        with self._save_lock:
            try:
                self.load_fingerprint_config()
                current_mappings = self._fingerprint_config.get("employeeMappings", [])
                
                # ===========================================================================
                # 确保每个映射中的 employee_id 和 employee_name 保持为字符串
                # ===========================================================================
                # 处理每个映射，确保字符串类型
                processed_mappings = []
                for m in mappings:
                    processed_mappings.append({
                        "employeeId": str(m.get("employeeId", "")),
                        "employeeName": str(m.get("employeeName", "")),
                        "fingerprintId": m.get("fingerprintId", 0)
                    })
                
                # 移除可能存在的旧映射
                new_fingerprint_ids = {m["fingerprintId"] for m in processed_mappings}
                current_mappings = [m for m in current_mappings if m.get("fingerprintId") not in new_fingerprint_ids]
                
                # 添加新映射
                current_mappings.extend(processed_mappings)
                current_mappings.sort(key=lambda x: x.get("fingerprintId", 0))
                
                self._fingerprint_config["employeeMappings"] = current_mappings
                
                # 保存配置
                save_result = self.save_fingerprint_config()
                if not save_result:
                    logger.error("保存指纹配置失败")
                    _show_message("保存指纹配置失败", True)
                    return False
                
                logger.info(f"批量添加映射成功，共 {len(processed_mappings)} 条")
                _show_message(f"批量添加映射成功，共 {len(processed_mappings)} 条")
                return True
                
            except Exception as e:
                logger.error(f"批量添加映射失败: {e}")
                _show_message(f"批量添加映射失败: {e}", True)
                return False
    
    # ===========================================================================
    #  清空所有映射
    # ===========================================================================
    def clear_all_mappings(self, save: bool = True) -> bool:
        """清空所有映射"""
        with self._save_lock:
            try:
                self._fingerprint_config["employeeMappings"] = []
                if save:
                    self.save_fingerprint_config()
                logger.info("已清空所有映射")
                _show_message("已清空所有映射")
                return True
            except Exception as e:
                logger.error(f"清空映射失败: {e}")
                _show_message(f"清空映射失败: {e}", True)
                return False
    
    # ========== ID分配方法 ==========
    
    def get_next_available_id(self) -> Optional[int]:
        """获取下一个可用的指纹ID"""
        with self._id_lock:
            try:
                self.load_fingerprint_config()
                
                mappings = self._fingerprint_config.get("employeeMappings", [])
                
                used_ids = set()
                for m in mappings:
                    fp_id = m.get("fingerprintId")
                    emp_id = m.get("employeeId", "")
                    if fp_id is not None and not emp_id.startswith("_RESERVED_"):
                        used_ids.add(fp_id)
                
                max_config_id = self._fingerprint_config.get("maxId", 1000)
                
                for i in range(1, max_config_id + 1):
                    if i not in used_ids:
                        logger.debug(f"找到可用ID: {i}")
                        _show_message(f"找到可用ID: {i}")
                        return i
                
                logger.warning(f"无可用的ID (max={max_config_id})")
                _show_message(f"警告: 无可用的ID", True)
                return None
                
            except Exception as e:
                logger.error(f"获取下一个可用ID失败: {e}")
                _show_message(f"获取下一个可用ID失败: {e}", True)
                return None
    
    # config_manager.py 中 add_mapping 方法
    def add_mapping(self, employee_id: str, employee_name: str, fingerprint_id: int) -> bool:
        """添加映射 - 简化版，不使用事务"""
        with self._save_lock:
            try:
                self.load_fingerprint_config()
                mappings = self._fingerprint_config.get("employeeMappings", [])
                
                # ===========================================================================
                #  确保 employee_id 和 employee_name 保持为字符串，保留前导零
                # ===========================================================================
                employee_id = str(employee_id)
                employee_name = str(employee_name)
                
                # 移除可能存在的预留记录
                mappings = [m for m in mappings if not (
                    m.get("fingerprintId") == fingerprint_id and 
                    m.get("employeeId", "").startswith("_RESERVED_")
                )]
                
                # 检查是否已存在正式记录
                for m in mappings:
                    if m.get("fingerprintId") == fingerprint_id:
                        emp_id = m.get("employeeId", "")
                        if not emp_id.startswith("_RESERVED_"):
                            logger.warning(f"指纹ID {fingerprint_id} 已存在")
                            _show_message(f"指纹ID {fingerprint_id} 已存在", True)
                            return False
                
                # 添加新映射
                mappings.append({
                    "employeeId": employee_id,
                    "employeeName": employee_name,
                    "fingerprintId": fingerprint_id
                })
                
                mappings.sort(key=lambda x: x.get("fingerprintId", 0))
                self._fingerprint_config["employeeMappings"] = mappings
                
                # 保存配置
                save_result = self.save_fingerprint_config()
                if not save_result:
                    logger.error("保存指纹配置失败")
                    _show_message("保存指纹配置失败", True)
                    return False
                
                logger.info(f"添加映射成功: {employee_id}({employee_name}) -> {fingerprint_id}")
                _show_message(f"添加映射成功: {employee_name} -> {fingerprint_id}")
                
                # 验证保存是否成功
                self.load_fingerprint_config()
                return True
                
            except Exception as e:
                logger.error(f"添加映射失败: {e}")
                _show_message(f"添加映射失败: {e}", True)
                return False
    
    def remove_mapping(self, employee_id: str = None, fingerprint_id: int = None, 
                      save: bool = True) -> bool:
        """删除映射"""
        if employee_id is None and fingerprint_id is None:
            raise ValueError("必须指定 employee_id 或 fingerprint_id")
        
        with self._save_lock:
            mappings = self._fingerprint_config.get("employeeMappings", [])
            original_length = len(mappings)
            
            if employee_id:
                mappings = [m for m in mappings if m.get("employeeId") != employee_id]
            if fingerprint_id:
                mappings = [m for m in mappings if m.get("fingerprintId") != fingerprint_id]
            
            if len(mappings) == original_length:
                logger.warning("未找到匹配的映射")
                _show_message("未找到匹配的映射", True)
                return False
            
            self._fingerprint_config["employeeMappings"] = mappings
            
            if save:
                self.save_fingerprint_config()
            
            logger.info(f"删除映射成功")
            _show_message(f"删除映射成功")
            return True
    
    # ========== 映射查询方法 ==========
    
    def get_valid_mappings(self) -> List[Dict[str, Any]]:
        """获取有效映射（排除预留记录）"""
        mappings = self._fingerprint_config.get("employeeMappings", [])
        valid = []
        for m in mappings:
            emp_id = m.get("employeeId", "")
            if not emp_id.startswith("_RESERVED_"):
                valid.append(copy.deepcopy(m))
        return valid
    
    def get_mapping_by_fingerprint(self, fingerprint_id: int) -> Optional[Dict]:
        """根据指纹ID获取映射"""
        mappings = self._fingerprint_config.get("employeeMappings", [])
        for m in mappings:
            if m.get("fingerprintId") == fingerprint_id:
                emp_id = m.get("employeeId", "")
                if not emp_id.startswith("_RESERVED_"):
                    return {
                        "employeeId": emp_id,
                        "employeeName": m.get("employeeName", "")
                    }
        return None
    
    def get_max_id_limit(self) -> int:
        """获取ID最大限制"""
        return self._fingerprint_config.get("maxId", 1000)


# 全局实例
config_mgr = ConfigManager()