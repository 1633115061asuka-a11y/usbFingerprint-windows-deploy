# language_manager.py
"""
语言管理模块 - 负责多语言支持
支持简体中文、英文、越南文
"""
import json
import os
import threading
from typing import Dict, Optional, List, Callable
from logger import get_child_logger

logger = get_child_logger('LanguageManager')


class LanguageManager:
    """语言管理器 - 单例模式"""
    
    _instance = None
    _lock = threading.Lock()
    
    # 支持的语言列表
    LANGUAGES = {
        'zh': {'name': '简体中文', 'file': 'zh.json'},
        'en': {'name': 'English', 'file': 'en.json'},
        'vi': {'name': 'Tiếng Việt', 'file': 'vi.json'}
    }
    
    DEFAULT_LANGUAGE = 'zh'
    CONFIG_FILE = 'language_config.json'
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(LanguageManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self._current_lang = self.DEFAULT_LANGUAGE
        self._translations: Dict[str, str] = {}
        self._observers: List[Callable] = []
        self._lock = threading.RLock()
        
        # 获取语言文件目录
        self._locale_dir = os.path.join(os.path.dirname(__file__), 'locales')
        if not os.path.exists(self._locale_dir):
            os.makedirs(self._locale_dir)
            logger.info(f"创建语言文件目录: {self._locale_dir}")
        
        # 加载配置
        self._load_config()
        # 加载语言文件
        self.load_language(self._current_lang)
        
        logger.info(f"LanguageManager初始化完成，当前语言: {self._current_lang}")
    
    def _load_config(self):
        """加载语言配置"""
        config_path = os.path.join(self._locale_dir, self.CONFIG_FILE)
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    lang = config.get('language', self.DEFAULT_LANGUAGE)
                    if lang in self.LANGUAGES:
                        self._current_lang = lang
                        logger.info(f"从配置文件加载语言: {lang}")
                    else:
                        logger.warning(f"配置文件中的语言 '{lang}' 不支持，使用默认语言")
        except Exception as e:
            logger.error(f"加载语言配置失败: {e}")
    
    def _save_config(self):
        """保存语言配置"""
        config_path = os.path.join(self._locale_dir, self.CONFIG_FILE)
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump({'language': self._current_lang}, f, indent=4, ensure_ascii=False)
            logger.info(f"保存语言配置: {self._current_lang}")
        except Exception as e:
            logger.error(f"保存语言配置失败: {e}")
    
    def load_language(self, lang_code: str) -> bool:
        """
        加载指定语言的翻译文件
        返回: 是否加载成功
        """
        if lang_code not in self.LANGUAGES:
            logger.error(f"不支持的语言: {lang_code}")
            return False
        
        lang_file = self.LANGUAGES[lang_code]['file']
        file_path = os.path.join(self._locale_dir, lang_file)
        
        try:
            if not os.path.exists(file_path):
                logger.error(f"语言文件不存在: {file_path}，请确保 locales 目录下有 {lang_file} 文件")
                return False
            
            with open(file_path, 'r', encoding='utf-8') as f:
                self._translations = json.load(f)
            
            self._current_lang = lang_code
            self._save_config()
            
            logger.info(f"加载语言成功: {lang_code} ({self.LANGUAGES[lang_code]['name']})，共 {len(self._translations)} 个翻译项")
            return True
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {file_path}, {e}")
            return False
        except Exception as e:
            logger.error(f"加载语言文件失败: {e}")
            return False
    
    def get(self, key: str, default: str = None) -> str:
        """
        获取翻译文本
        
        参数:
            key: 翻译键
            default: 默认值，如果未找到则返回此值
        
        返回:
            翻译后的文本
        """
        with self._lock:
            value = self._translations.get(key)
            if value is None:
                if default is not None:
                    return default
                logger.debug(f"未找到翻译键: {key}")
                return key
            return value
    
    def get_format(self, key: str, *args, **kwargs) -> str:
        """
        获取格式化后的翻译文本
        
        用法:
            get_format('status_verify_success', 123)
            get_format('msg_upload_complete', success=5, failed=2)
        
        参数:
            key: 翻译键
            *args: 位置参数
            **kwargs: 关键字参数
        
        返回:
            格式化后的翻译文本
        """
        text = self.get(key)
        if args:
            return text.format(*args)
        elif kwargs:
            return text.format(**kwargs)
        return text
    
    def get_current_lang(self) -> str:
        """获取当前语言代码"""
        return self._current_lang
    
    def get_language_name(self, lang_code: str = None) -> str:
        """获取语言名称"""
        if lang_code is None:
            lang_code = self._current_lang
        return self.LANGUAGES.get(lang_code, {}).get('name', lang_code)
    
    def get_supported_languages(self) -> Dict[str, str]:
        """获取支持的语言列表"""
        return {code: info['name'] for code, info in self.LANGUAGES.items()}
    
    def set_language(self, lang_code: str, callback: Callable = None) -> bool:
        """
        切换语言
        
        参数:
            lang_code: 语言代码 ('zh', 'en', 'vi')
            callback: 语言切换完成后的回调函数
        
        返回:
            是否切换成功
        """
        if lang_code == self._current_lang:
            return True
        
        if self.load_language(lang_code):
            # 通知所有观察者
            if callback:
                callback()
            for observer in self._observers:
                try:
                    observer()
                except Exception as e:
                    logger.error(f"通知语言观察者失败: {e}")
            return True
        
        return False
    
    def register_observer(self, callback: Callable):
        """
        注册语言切换观察者
        
        参数:
            callback: 语言切换时调用的回调函数
        """
        if callback not in self._observers:
            self._observers.append(callback)
            logger.debug(f"注册语言观察者: {callback.__name__}")
    
    def unregister_observer(self, callback: Callable):
        """
        注销语言切换观察者
        
        参数:
            callback: 要注销的回调函数
        """
        if callback in self._observers:
            self._observers.remove(callback)
            logger.debug(f"注销语言观察者: {callback.__name__}")
    
    def is_translation_key_exists(self, key: str) -> bool:
        """检查翻译键是否存在"""
        return key in self._translations
    
    def get_all_keys(self) -> List[str]:
        """获取所有翻译键"""
        return list(self._translations.keys())
    
    def reload(self) -> bool:
        """重新加载当前语言文件"""
        return self.load_language(self._current_lang)
    
    def get_missing_keys(self) -> List[str]:
        """获取所有缺失的翻译键（用于调试）"""
        # 这是一个辅助方法，用于开发时检查哪些键缺失
        # 实际使用中不需要调用
        return []


# 全局实例
lang_manager = LanguageManager()


def t(key: str, *args, **kwargs) -> str:
    """
    获取翻译文本的快捷函数
    
    用法:
        t('app_title')                           # 简单获取
        t('status_verify_success', 123)          # 位置参数格式化
        t('msg_upload_complete', success=5, failed=2)  # 关键字参数格式化
    
    参数:
        key: 翻译键
        *args: 位置参数
        **kwargs: 关键字参数
    
    返回:
        翻译后的文本
    """
    if args or kwargs:
        return lang_manager.get_format(key, *args, **kwargs)
    return lang_manager.get(key)


# 导出便捷函数
__all__ = ['lang_manager', 't']