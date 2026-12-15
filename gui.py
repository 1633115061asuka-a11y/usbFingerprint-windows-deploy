#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
指纹系统GUI主界面 - 界面层
负责用户交互、数据显示
"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, font, simpledialog
import os
import threading
from datetime import datetime
from typing import Optional, List, Dict 
import atexit
import time
from fpsdk import constants
from logger import get_child_logger
from config_manager import config_mgr
from timer_manager import timer_manager
from device import device
from task_manager import task_manager, TaskPriority
from text_queue import get_text_queue
from platform_utils import platform_utils
from database import db_manager
from language_manager import lang_manager, t

logger = get_child_logger('gui')


class FingerprintGUI:
    """指纹系统GUI主类 - 界面层"""
    
    def __init__(self):
        self.root: Optional[tk.Tk] = None
        self.buttons_frame: Optional[tk.Frame] = None
        self.text_display: Optional[scrolledtext.ScrolledText] = None
        
        # 登记界面变量
        self.table_frame: Optional[tk.Frame] = None
        self.employee_id_var: Optional[tk.StringVar] = None
        self.employee_name_var: Optional[tk.StringVar] = None
        self.fingerprint_id_var: Optional[tk.StringVar] = None
        self.enroll_btn: Optional[tk.Button] = None
        self.info_text: Optional[scrolledtext.ScrolledText] = None
        
        self.status_var: Optional[tk.StringVar] = None
        self.button_font: Optional[tuple] = None
        self.title_font: Optional[tuple] = None
        self.text_font: Optional[tuple] = None
        
        # 保存UI组件引用以便语言切换时更新
        self.ui_components = {
            'title_label': None,
            'buttons': [],
            'labels': [],
            'menu_items': {}
        }
        
        # 目录
        self.fp_dir = "fp"
        self.fbmp_dir = "fbmp"
        
        # 文本队列
        self.text_queue = get_text_queue()
        self.running = True
        
        # 操作锁
        self.operation_lock = threading.Lock()
        
        # ========== 模式切换相关变量 ==========
        self.service_mode = True  # False=自由模式, True=指纹验证服务模式
        self.service_thread = None  # 服务模式后台线程
        self.service_running = False  # 服务线程运行标志
        self.mode_lock = threading.Lock()  # 模式切换锁，防止竞态
        # ========== 结束 ==========
        
        # 创建目录
        os.makedirs(self.fp_dir, exist_ok=True)
        os.makedirs(self.fbmp_dir, exist_ok=True)
        
        # 注册语言切换回调
        lang_manager.register_observer(self._update_ui_language)
        
        atexit.register(self.cleanup)
        
        logger.info("FingerprintGUI初始化完成")
    
    def _detect_fonts(self):
        """检测系统可用字体，选择支持多语言的字体（必须在 root 窗口创建后调用）"""
        import tkinter.font as tkfont
        
        try:
            # 获取系统所有可用字体
            available_fonts = set(tkfont.families())
            logger.info(f"检测到 {len(available_fonts)} 种可用字体")
        except Exception as e:
            logger.warning(f"获取字体列表失败: {e}，使用默认字体")
            # 使用后备字体
            self.title_font = ('Helvetica', 24, 'bold')
            self.button_font = ('Arial', 14, 'bold')
            self.text_font = ('Consolas', 11)
            return
        
        # 根据平台设置字体优先级
        if platform_utils.is_windows:
            # Windows 字体优先级
            font_candidates = [
                '微软雅黑',
                'Microsoft YaHei',
                'SimHei',
                'Arial',
                'Segoe UI'
            ]
        elif platform_utils.is_linux:
            # Linux 字体优先级
            font_candidates = [
                'Noto Sans CJK SC',
                'Noto Sans CJK TC', 
                'Noto Sans',
                'WenQuanYi Micro Hei',
                'DejaVu Sans',
                'Sans'
            ]
        else:
            # macOS 或其他
            font_candidates = [
                'PingFang SC',
                'Helvetica Neue',
                'Arial'
            ]
        
        # 查找可用字体
        self.title_font = None
        self.button_font = None
        self.text_font = None
        
        for font_name in font_candidates:
            if font_name in available_fonts:
                self.title_font = (font_name, 24, 'bold')
                self.button_font = (font_name, 14, 'bold')
                self.text_font = (font_name, 11)
                logger.info(f"使用字体: {font_name}")
                break
        
        # 后备字体（如果都不存在）
        if self.title_font is None:
            logger.warning("未找到推荐字体，使用系统默认字体")
            self.title_font = ('Helvetica', 24, 'bold')
            self.button_font = ('Arial', 14, 'bold')
            self.text_font = ('Consolas', 11)
        
        # 越南文特殊检查：Linux 下检查 Noto Sans 字体
        if platform_utils.is_linux:
            noto_fonts = [f for f in available_fonts if 'Noto' in f]
            if not noto_fonts:
                logger.warning("未检测到 Noto Sans 字体，越南文可能显示异常")
                logger.warning("请安装: sudo apt install fonts-noto-cjk fonts-noto-cjk-extra")
    
    def init_ui(self):
        """初始化UI"""
        try:
            self.root = tk.Tk()
            self.root.title(t('app_title') + " - GUI模式")
            self.root.configure(bg='darkblue')
            self.root.geometry("1400x700")
            
            style = ttk.Style()
            style.configure('TLabel', foreground='black')
            style.configure('TButton', foreground='black')
            
            self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
            self.root.bind_all("<Control-c>", self.handle_ctrl_c)
            self.root.bind_all("<Control-v>", self.handle_ctrl_v)
            
            # ========== 在创建 root 窗口后检测字体 ==========
            self._detect_fonts()
            
            # 标题
            title_label = tk.Label(
                self.root, 
                text=t('app_title'), 
                font=self.title_font,
                bg='darkblue',
                fg='white'
            )
            title_label.pack(pady=10)
            self.ui_components['title_label'] = title_label
            
            # 主框架
            main_frame = tk.Frame(self.root, bg='darkblue')
            main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            
            # 左侧按钮框架
            self._create_left_panel(main_frame)
            
            # 中间登记框架
            self._create_center_panel(main_frame)
            
            # 右侧显示框架
            self._create_right_panel(main_frame)
            
            # 状态栏
            self._create_status_bar()
            
            # 创建菜单
            self._create_menu()
            
            # 启动文本显示线程
            self._start_text_display_thread()
            
            logger.info("UI初始化完成")
            
            # 启动后自动连接设备
            self.root.after(1000, self._auto_connect_device)
            self.root.after(1500, self._generate_next_fingerprint_id)

            # 默认是服务模式，自动启动服务线程
            if self.service_mode:
                self.root.after(1000, self._auto_start_service_mode)
            
            # 确保初始按钮状态正确
            self.root.after(100, self._update_buttons_state)
            
        except Exception as e:
            logger.error(f"UI初始化失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise

    def _create_left_panel(self, parent):
        """创建左侧按钮面板"""
        self.buttons_frame = tk.Frame(parent, bg='darkblue', width=250)
        self.buttons_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        self.buttons_frame.pack_propagate(False)
        
        # 确保字体已设置
        btn_font = self.button_font if self.button_font else ('Arial', 14, 'bold')
        
        buttons = [
            ("btn_enroll", self.on_enroll_click),
            ("btn_identify", self.on_identify_buffer_click), 
            ("btn_toggle_mode", self.toggle_mode), 
            ("btn_list", self.on_show_list_click),
            ("btn_delete_all", self.on_delete_all_click),
            ("btn_upload_db", self.on_upload_to_db),
            ("btn_download_db", self.on_download_from_db),
            ("btn_exit", self.on_closing)
        ]
        
        for key, command in buttons:
            btn = tk.Button(
                self.buttons_frame,
                text=t(key),
                command=command,
                font=btn_font,
                bg='lightblue',
                fg='black',
                width=20,
                height=1,
                relief=tk.RAISED,
                bd=3
            )
            btn.pack(pady=4, padx=5)
            self.ui_components['buttons'].append({'widget': btn, 'key': key})
    
    def _create_center_panel(self, parent):
        """创建中间登记面板"""
        self.table_frame = tk.Frame(parent, bg='lightblue', width=350)
        self.table_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        self.table_frame.pack_propagate(False)
        
        # 标题
        panel_title = tk.Label(
            self.table_frame,
            text=t('panel_title'),
            font=('Helvetica', 16, 'bold'),
            bg='lightblue',
            fg='darkblue'
        )
        panel_title.pack(pady=10)
        self.ui_components['labels'].append({'widget': panel_title, 'key': 'panel_title'})
        
        # 输入框架
        input_frame = tk.Frame(self.table_frame, bg='lightblue')
        input_frame.pack(pady=10, padx=20, fill=tk.X)
        
        # 职员ID
        lbl_employee_id = tk.Label(input_frame, text=t('label_employee_id'), bg='lightblue', font=('Arial', 12))
        lbl_employee_id.grid(row=0, column=0, padx=5, pady=5, sticky='e')
        self.ui_components['labels'].append({'widget': lbl_employee_id, 'key': 'label_employee_id'})
        
        self.employee_id_var = tk.StringVar()
        self.employee_id_var.trace('w', self._check_registration_ready)
        tk.Entry(input_frame, textvariable=self.employee_id_var, width=20, font=('Arial', 12)).grid(row=0, column=1, padx=5, pady=5)
        
        # 姓名
        lbl_employee_name = tk.Label(input_frame, text=t('label_employee_name'), bg='lightblue', font=('Arial', 12))
        lbl_employee_name.grid(row=1, column=0, padx=5, pady=5, sticky='e')
        self.ui_components['labels'].append({'widget': lbl_employee_name, 'key': 'label_employee_name'})
        
        self.employee_name_var = tk.StringVar()
        self.employee_name_var.trace('w', self._check_registration_ready)
        tk.Entry(input_frame, textvariable=self.employee_name_var, width=20, font=('Arial', 12)).grid(row=1, column=1, padx=5, pady=5)
        
        # 指纹ID
        lbl_fingerprint_id = tk.Label(input_frame, text=t('label_fingerprint_id'), bg='lightblue', font=('Arial', 12))
        lbl_fingerprint_id.grid(row=2, column=0, padx=5, pady=5, sticky='e')
        self.ui_components['labels'].append({'widget': lbl_fingerprint_id, 'key': 'label_fingerprint_id'})
        
        self.fingerprint_id_var = tk.StringVar()
        self.fingerprint_id_var.trace('w', self._check_registration_ready)
        tk.Entry(input_frame, textvariable=self.fingerprint_id_var, width=20, font=('Arial', 12)).grid(row=2, column=1, padx=5, pady=5)
        
        # 查询按钮
        self.query_btn = tk.Button(
            input_frame,
            text=t('btn_query_user'),
            command=self.query_user_table,
            font=('Arial', 12),
            bg='lightgreen',
            fg='black',
            width=15
        )
        self.query_btn.grid(row=3, column=0, columnspan=2, pady=10)
        self.ui_components['buttons'].append({'widget': self.query_btn, 'key': 'btn_query_user'})
        
        # 登记按钮
        self.enroll_btn = tk.Button(
            input_frame,
            text=t('btn_start_enroll'),
            command=self.on_enroll_click,
            font=('Arial', 14, 'bold'),
            bg='orange',
            fg='black',
            width=15,
            state='disabled'
        )
        self.enroll_btn.grid(row=4, column=0, columnspan=2, pady=10)
        self.ui_components['buttons'].append({'widget': self.enroll_btn, 'key': 'btn_start_enroll'})
        
        # 底部状态提示
        hint_label = tk.Label(
            self.table_frame,
            text=t('hint_fill_info'),
            bg='lightblue',
            fg='darkblue',
            font=('Arial', 10)
        )
        hint_label.pack(pady=5)
        self.ui_components['labels'].append({'widget': hint_label, 'key': 'hint_fill_info'})
        
        # 初始状态下（服务模式）禁用查询按钮
        if hasattr(self, 'service_mode') and self.service_mode:
            self.query_btn.config(state='disabled', bg='gray')
    
    def _create_right_panel(self, parent):
        """创建右侧显示面板"""
        right_frame = tk.Frame(parent, bg='darkblue', width=550)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        right_frame.pack_propagate(False)
        
        # 设备信息
        info_frame = tk.Frame(right_frame, bg='lightblue', relief=tk.RAISED, bd=2)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.device_info_var = tk.StringVar()
        self.device_info_var.set(t('device_status_disconnected'))
        tk.Label(
            info_frame, 
            textvariable=self.device_info_var,
            font=('Helvetica', 12),
            bg='lightblue',
            fg='black'
        ).pack(pady=5, padx=10)
        
        # 文本显示区域
        text_frame = tk.Frame(right_frame, bg='darkblue')
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        # 确保文本字体已设置
        display_font = self.text_font if self.text_font else ('Consolas', 11)
        
        self.text_display = scrolledtext.ScrolledText(
            text_frame,
            wrap=tk.WORD,
            background='#f0f0f0',
            foreground='black',
            font=display_font,
            height=20
        )
        self.text_display.pack(fill=tk.BOTH, expand=True)
    
    def _create_status_bar(self):
        """创建状态栏"""
        status_frame = tk.Frame(self.root, bg='darkblue', height=40)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.status_var = tk.StringVar()
        self.status_var.set(t('status_ready_service'))

        tk.Label(
            status_frame,
            textvariable=self.status_var,
            bg='yellow',
            fg='black',
            font=('Helvetica', 14, 'bold'),
            relief=tk.SUNKEN,
            anchor=tk.W
        ).pack(fill=tk.X, padx=10, pady=5)
    
    def _create_menu(self):
        """创建菜单"""
        menubar = tk.Menu(self.root)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label=t('menu_connect'), command=self.connect_device)
        file_menu.add_command(label=t('menu_close'), command=self.close_device)
        file_menu.add_separator()
        file_menu.add_command(label=t('menu_exit'), command=self.on_closing)
        menubar.add_cascade(label=t('menu_file'), menu=file_menu)
        
        # 设置菜单
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label=t('menu_device_info'), command=self.show_device_info)
        settings_menu.add_command(label=t('menu_clear_display'), command=self.clear_display)
        
        # 语言子菜单 - 修复 lambda 闭包问题
        lang_menu = tk.Menu(settings_menu, tearoff=0)
        for lang_code, lang_name in lang_manager.get_supported_languages().items():
            # 使用默认参数捕获当前值，避免闭包问题
            lang_menu.add_command(
                label=lang_name,
                command=lambda code=lang_code: self._switch_language(code)
            )
        settings_menu.add_cascade(label=t('menu_language'), menu=lang_menu)
        
        settings_menu.add_separator()
        settings_menu.add_command(label=t('menu_about'), command=self.show_about)
        menubar.add_cascade(label=t('menu_settings'), menu=settings_menu)
        
        self.root.config(menu=menubar)
        
        # 保存菜单项引用
        self.ui_components['menu_items'] = {
            'file_menu': file_menu,
            'settings_menu': settings_menu,
            'lang_menu': lang_menu
        }
    
    def _switch_language(self, lang_code: str):
        """切换语言"""
        def after_switch():
            # ========== 1. 清空显示区域 ==========
            self._clear_display_area()
            
            # ========== 2. 更新所有UI文本 ==========
            self._update_ui_language()
            
            # ========== 3. 显示切换成功提示 ==========
            success_msg = t('msg_language_switched', lang_manager.get_language_name(lang_code))
            self._show_message(success_msg)
            logger.info(success_msg)
    
        lang_manager.set_language(lang_code, after_switch)
    
    def _clear_display_area(self):
        """清空右侧显示区域"""
        try:
            if self.text_display:
                # 删除文本框中的所有内容（从第1行第0列到末尾）
                self.text_display.delete(1.0, tk.END)
                logger.debug("显示区域已清空")
        except Exception as e:
            logger.error(f"清空显示区域失败: {e}")
    
    
    def _update_ui_language(self):
        """更新UI所有文本（语言切换时调用）"""
        try:
            # 检查窗口是否存在
            if not self.root or not self.root.winfo_exists():
                return
            
            # ========== 清空显示区域（确保在更新UI前清空） ==========
            self._clear_display_area()
            
            # 更新窗口标题
            self.root.title(t('app_title') + " - GUI模式")
            
            # 更新标题标签
            if self.ui_components['title_label']:
                self.ui_components['title_label'].config(text=t('app_title'))
            
            # 更新所有按钮文本
            for btn_info in self.ui_components['buttons']:
                try:
                    btn_info['widget'].config(text=t(btn_info['key']))
                except Exception as e:
                    logger.debug(f"更新按钮文本失败: {btn_info['key']}, {e}")
            
            # 更新所有标签文本
            for label_info in self.ui_components['labels']:
                try:
                    label_info['widget'].config(text=t(label_info['key']))
                except Exception as e:
                    logger.debug(f"更新标签文本失败: {label_info['key']}, {e}")
            
            # 更新菜单项
            self._update_menu_language()
            
            # 更新状态栏
            if self.service_mode:
                self.status_var.set(t('status_ready_service'))
            else:
                self.status_var.set(t('status_ready_free'))
            
            # 更新设备信息标签
            if device.is_connected:
                self.device_info_var.set(t('device_status_connected'))
            else:
                self.device_info_var.set(t('device_status_disconnected'))
            
            logger.info("UI语言更新完成")
            
        except Exception as e:
            logger.error(f"更新UI语言失败: {e}")
    
    def _update_menu_language(self):
        """更新菜单语言"""
        try:
            menubar = self.root.nametowidget(self.root['menu'])
            if menubar:
                # 更新根菜单项
                menubar.entryconfig(0, label=t('menu_file'))
                menubar.entryconfig(1, label=t('menu_settings'))
                
                # 更新文件菜单
                if menubar.winfo_children():
                    file_menu = menubar.winfo_children()[0]
                    if file_menu:
                        file_menu.entryconfig(0, label=t('menu_connect'))
                        file_menu.entryconfig(1, label=t('menu_close'))
                        file_menu.entryconfig(3, label=t('menu_exit'))
                    
                    # 更新设置菜单
                    if len(menubar.winfo_children()) > 1:
                        settings_menu = menubar.winfo_children()[1]
                        if settings_menu:
                            settings_menu.entryconfig(0, label=t('menu_device_info'))
                            settings_menu.entryconfig(1, label=t('menu_clear_display'))
                            settings_menu.entryconfig(2, label=t('menu_language'))
                            settings_menu.entryconfig(4, label=t('menu_about'))
        except Exception as e:
            logger.debug(f"更新菜单语言失败: {e}")
    
    # ===========================================================================
    # 自动连接和服务模式
    # ===========================================================================
    
    def _auto_start_service_mode(self):
        """自动启动服务模式"""
        logger.info("自动启动服务模式")
        self.root.after(1000, self._delayed_start_service)

    def _delayed_start_service(self):
        """延迟启动服务"""
        if not self.root or not self.root.winfo_exists():
            return
        
        if device.is_connected and device.device_handle != 0:
            self._start_service_mode()
            self._update_buttons_state()
        else:
            logger.info("设备未就绪，等待设备连接...")
            if self.root and self.root.winfo_exists():
                self.root.after(1000, self._delayed_start_service)

    def _auto_connect_device(self):
        """自动连接设备 - 程序启动时调用"""
        def task():
            with self.operation_lock:
                self._show_message_safe(t('msg_auto_connect'))
                if device.open_device():
                    self.device_info_var.set(t('device_status_connected'))
                    self._show_message_safe(t('msg_connect_success'))
                    logger.info("设备已连接并保持")
                    
                    self._show_message_safe(t('msg_warmup_in_progress'))
                    if device.warmup_buffer():
                        self._show_message_safe(t('msg_warmup_success'))
                    else:
                        self._show_message_safe(t('msg_warmup_failed_warning'), True)
                else:
                    self._show_message_safe(t('msg_connect_failed'), True)
        
        task_manager.submit_task("auto_connect", task, priority=TaskPriority.HIGH)
    
    # ===========================================================================
    # 登记检查
    # ===========================================================================
    
    def _check_registration_ready(self, *args):
        """检查登记数据是否完整"""
        if self.service_mode:
            self.enroll_btn.config(state='disabled', bg='gray')
            return
        
        if (self.employee_id_var.get().strip() and 
            self.employee_name_var.get().strip() and 
            self.fingerprint_id_var.get().strip()):
            self.enroll_btn.config(state='normal', bg='green')
        else:
            self.enroll_btn.config(state='disabled', bg='orange')
    
    def _generate_next_fingerprint_id(self):
        """生成下一个可用的指纹ID"""
        try:
            existing_ids = []
            if os.path.isdir(self.fp_dir):
                for filename in os.listdir(self.fp_dir):
                    if filename.isdigit():
                        existing_ids.append(int(filename))
            
            next_id = 1
            if existing_ids:
                next_id = max(existing_ids) + 1
            
            max_id = config_mgr.get_max_id_limit()
            if next_id > max_id:
                for i in range(1, max_id + 1):
                    if i not in existing_ids:
                        next_id = i
                        break
                else:
                    self._show_message_safe(t('msg_id_warning'), True)
                    return
            
            self.fingerprint_id_var.set(str(next_id))
            logger.info(f"自动生成下一个可用指纹ID: {next_id}")
            self._show_message_safe(t('msg_auto_generate_id', next_id))
            
        except Exception as e:
            logger.error(f"生成指纹ID失败: {e}")
            self._show_message_safe(f"❌ {t('msg_auto_generate_id', '')}: {e}", True)
    
    def _insert_text(self, text: str):
        """在主线程中插入文本"""
        try:
            if self.text_display:
                self.text_display.insert(tk.END, text)
                self.text_display.see(tk.END)
                self.text_display.update_idletasks()
        except Exception as e:
            logger.error(f"插入文本失败: {e}")

    def _start_text_display_thread(self):
        """启动文本显示线程"""
        def display_loop():
            while self.running:
                try:
                    text = self.text_queue.get(timeout=0.5)
                    if text and self.root and self.root.winfo_exists():
                        self.root.after(0, lambda t=text: self._insert_text(t))
                except Exception as e:
                    logger.error(f"显示文本失败: {e}")
        
        thread = threading.Thread(target=display_loop, daemon=True)
        thread.start()
        logger.debug("文本显示线程已启动")
    
    def _show_message(self, msg: str, is_error: bool = False):
        """显示消息 - 主线程调用版本"""
        prefix = "❌ " if is_error else "✅ "
        
        try:
            if self.text_display:
                width_pixels = self.text_display.winfo_width()
                char_width = max(40, width_pixels // 8)
            else:
                char_width = 80
        except:
            char_width = 80
        
        if len(msg) > char_width:
            words = msg.split()
            lines = []
            current_line = ""
            for word in words:
                if len(current_line) + len(word) + 1 <= char_width:
                    if current_line:
                        current_line += " " + word
                    else:
                        current_line = word
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
            if current_line:
                lines.append(current_line)
            
            for line in lines:
                self.text_queue.put(f"{prefix}{line}\n")
        else:
            self.text_queue.put(f"{prefix}{msg}\n")
        
        self.status_var.set(msg[:50] + "..." if len(msg) > 50 else msg)
    
    def _show_message_safe(self, msg: str, is_error: bool = False):
        """安全显示消息（线程安全）"""
        try:
            # 检查主窗口是否还存在
            if not self.root or not self.root.winfo_exists():
                return
            
            prefix = "❌ " if is_error else "✅ "
            
            try:
                if self.text_display:
                    width_pixels = self.text_display.winfo_width()
                    char_width = max(40, width_pixels // 8)
                else:
                    char_width = 80
            except:
                char_width = 80
            
            if len(msg) > char_width:
                words = msg.split()
                lines = []
                current_line = ""
                for word in words:
                    if len(current_line) + len(word) + 1 <= char_width:
                        if current_line:
                            current_line += " " + word
                        else:
                            current_line = word
                    else:
                        if current_line:
                            lines.append(current_line)
                        current_line = word
                if current_line:
                    lines.append(current_line)
                
                for line in lines:
                    self.text_queue.put(f"{prefix}{line}\n")
            else:
                self.text_queue.put(f"{prefix}{msg}\n")
            
            # 使用 after 安全更新状态栏
            if self.root and self.root.winfo_exists():
                self.root.after(0, lambda: self.status_var.set(msg[:50] + "..." if len(msg) > 50 else msg))
            
        except Exception as e:
            logger.debug(f"安全显示消息失败: {e}")
    
    def _update_status_safe(self, msg: str):
        """安全更新状态栏（线程安全）"""
        try:
            if self.root and self.root.winfo_exists():
                self.root.after(0, lambda: self.status_var.set(msg))
        except Exception as e:
            logger.debug(f"安全更新状态栏失败: {e}")
    
    def _prepare_next_enrollment(self):
        """准备下一个登记"""
        self.employee_id_var.set("")
        self.employee_name_var.set("")
        self._generate_next_fingerprint_id()
        self.enroll_btn.config(state='disabled', bg='orange')
        self._show_message("")
        self._show_message("-" * 50)
        self._show_message(t('msg_next_enrollment'))
        self._show_message("-" * 50)
        self._show_message("")
    
    def _reenable_enroll_button(self):
        """重新启用登记按钮"""
        if (self.employee_id_var.get().strip() and 
            self.employee_name_var.get().strip() and 
            self.fingerprint_id_var.get().strip()):
            self.enroll_btn.config(state='normal', bg='green')
        else:
            self.enroll_btn.config(state='disabled', bg='orange')
    
    # ========== 设备操作 ==========
    
    def connect_device(self):
        """连接设备"""
        def task():
            with self.operation_lock:
                self._show_message_safe(t('msg_auto_connect'))
                if device.open_device():
                    self.device_info_var.set(t('device_status_connected'))
                    self._show_message_safe(t('msg_connect_success'))
                else:
                    self._show_message_safe(t('msg_connect_failed'), True)
        
        task_manager.submit_task("connect", task, priority=TaskPriority.HIGH)
    
    def close_device(self):
        """关闭设备"""
        def task():
            with self.operation_lock:
                device.close_device()
                self.device_info_var.set(t('device_status_disconnected'))
                self._show_message_safe(t('msg_device_closed'))
        
        task_manager.submit_task("close", task)
    
    def show_device_info(self):
        """显示设备信息"""
        def task():
            if device.device_handle == 0:
                self._show_message_safe(t('msg_register_device_not_connected'), True)
                return
            
            sn = device.get_device_uid(device.device_handle)
            self._show_message_safe(t('msg_device_uid', sn))
        
        task_manager.submit_task("device_info", task)
    
    # ===========================================================================
    # 模式切换
    # ===========================================================================
    
    def toggle_mode(self):
        """切换工作模式"""
        with self.mode_lock:
            new_mode = not self.service_mode
            
            if new_mode:
                self.service_mode = True
                self._show_message_safe(t('msg_mode_switch_service'))
                self.status_var.set(t('status_ready_service'))
                self.employee_id_var.set("")
                self.employee_name_var.set("")
                self._start_service_mode()
            else:
                self.service_mode = False
                self._show_message_safe(t('msg_mode_switch_free'))
                self.status_var.set(t('status_ready_free'))
                self._stop_service_mode()
            
            self._update_buttons_state()
    
    def _update_buttons_state(self):
        """根据当前模式更新按钮状态"""
        if not self.buttons_frame:
            return
            
        for widget in self.buttons_frame.winfo_children():
            if isinstance(widget, tk.Button):
                btn_text = widget.cget("text")
                if "切换模式" in btn_text or "Toggle Mode" in btn_text or "Chuyển Chế Độ" in btn_text or "退出" in btn_text or "Exit" in btn_text or "Thoát" in btn_text:
                    continue
                
                if self.service_mode:
                    widget.config(state='disabled', bg='gray')
                else:
                    widget.config(state='normal', bg='lightblue')
        
        if hasattr(self, 'query_btn') and self.query_btn:
            if self.service_mode:
                self.query_btn.config(state='disabled', bg='gray')
            else:
                self.query_btn.config(state='normal', bg='lightgreen')
        
        if hasattr(self, 'enroll_btn') and self.enroll_btn:
            if self.service_mode:
                self.enroll_btn.config(state='disabled', bg='gray')
            else:
                if (self.employee_id_var.get().strip() and 
                    self.employee_name_var.get().strip() and 
                    self.fingerprint_id_var.get().strip()):
                    self.enroll_btn.config(state='normal', bg='green')
                else:
                    self.enroll_btn.config(state='disabled', bg='orange')
    
    def _start_service_mode(self):
        """启动服务模式后台线程"""
        if self.service_thread and self.service_thread.is_alive():
            self._stop_service_mode()
        
        self.service_running = True
        self.service_thread = threading.Thread(
            target=self._service_mode_loop,
            name="ServiceModeThread",
            daemon=True
        )
        self.service_thread.start()
        logger.info("服务模式线程已启动")
    
    def _stop_service_mode(self):
        """停止服务模式后台线程"""
        self.service_running = False
        if self.service_thread:
            logger.info("等待服务模式线程退出...")
            self.service_thread.join(timeout=3.0)
            if self.service_thread.is_alive():
                logger.warning("服务模式线程未能及时退出")
            self.service_thread = None
        logger.info("服务模式线程已停止")
    
    def _service_mode_loop(self):
        """服务模式主循环"""
        logger.info("服务模式循环开始")
        
        # 等待设备连接（最多等待5秒）
        wait_start = time.time()
        while time.time() - wait_start < 5 and self.service_running and self.service_mode:
            if device.is_connected and device.device_handle != 0:
                self._show_message_safe(t('msg_service_device_ready'))
                break
            time.sleep(0.5)
        else:
            if self.service_running and self.service_mode:
                self._show_message_safe(t('msg_service_connecting'))
                if not device.open_device():
                    self._show_message_safe(t('msg_service_connect_failed'), True)
                    # 使用 after 在主线程中执行切换
                    if self.root and self.root.winfo_exists():
                        self.root.after(0, lambda: self.toggle_mode())
                    return
        
        if self.service_running and self.service_mode:
            self._show_message_safe(t('msg_service_warming'))
            device.warmup_buffer()
        
        consecutive_failures = 0
        
        while self.service_running and self.service_mode:
            try:
                # 检查主窗口是否还存在
                if not self.root or not self.root.winfo_exists():
                    logger.info("主窗口已关闭，退出服务模式")
                    break
                
                success, fp_id, score, msg = device.identify_fingerprint(use_buffer=True)
                
                if success and fp_id:
                    consecutive_failures = 0
                    mapping = config_mgr.get_mapping_by_fingerprint(fp_id)
                    current_time = datetime.now().strftime("%H:%M:%S")
                    
                    if mapping:
                        success_msg = f"[{current_time}] {t('status_verify_success', fp_id)} - {t('label_employee_id')} {mapping['employeeId']} {t('label_employee_name')} {mapping['employeeName']}"
                    else:
                        success_msg = f"[{current_time}] {t('status_verify_success', fp_id)} ({t('msg_identify_no_mapping')})"
                    
                    self._show_message_safe(success_msg)
                    self._update_status_safe(t('status_verify_success', fp_id))
                else:
                    consecutive_failures += 1
                    if consecutive_failures % 5 == 1:
                        self._show_message_safe(t('msg_service_waiting', consecutive_failures))
                    self._update_status_safe(t('status_service_waiting'))
                
                time.sleep(0.1)
                
            except Exception as e:
                logger.error(f"服务模式异常: {e}")
                if self.service_running and self.service_mode:
                    self._show_message_safe(t('msg_service_exception', str(e)), True)
                time.sleep(1)
        
        logger.info("服务模式循环结束")
    
    # ========== 按钮事件处理 ==========
    
    def on_enroll_click(self):
        """登记按钮点击事件"""
        employee_id = self.employee_id_var.get().strip()
        employee_name = self.employee_name_var.get().strip()
        fingerprint_id_str = self.fingerprint_id_var.get().strip()
        
        if not employee_id or not employee_name or not fingerprint_id_str:
            messagebox.showerror(t('msg_error'), t('msg_fill_info'))
            return
        
        try:
            fingerprint_id = int(fingerprint_id_str)
        except ValueError:
            messagebox.showerror(t('msg_error'), t('msg_fingerprint_id_digit'))
            return
        
        if device.device_handle == 0 or not device.is_connected:
            self._show_message(t('msg_enroll_device_not_connected'))
            self.connect_device()
            self.root.after(1500, lambda: self._start_enrollment(employee_id, employee_name, fingerprint_id))
            return
        
        self._start_enrollment(employee_id, employee_name, fingerprint_id)
    
    def _start_enrollment(self, employee_id: str, employee_name: str, fingerprint_id: int):
        """开始登记流程"""
        employee_id = str(employee_id)
        employee_name = str(employee_name)
        
        self._show_message(t('msg_enroll_starting', fingerprint_id, employee_id, employee_name))
        self.enroll_btn.config(state='disabled', bg='orange')
        
        def task():
            try:
                def progress_callback(state_code, msg):
                    self._show_message(msg)
                
                success, msg = device.enroll_fingerprint(
                    fingerprint_id=fingerprint_id,
                    progress_callback=progress_callback
                )
                
                if success:
                    feature_file = os.path.join(self.fp_dir, str(fingerprint_id))
                    feature_data = None
                    if os.path.exists(feature_file):
                        with open(feature_file, 'rb') as f:
                            feature_data = f.read()
                    
                    if config_mgr.add_mapping(employee_id, employee_name, fingerprint_id):
                        self._show_message(t('msg_enroll_success_local', fingerprint_id))
                        self._show_message(t('msg_enroll_mapping', employee_id, employee_name, fingerprint_id))
                        
                        if feature_data:
                            db_success, db_msg = db_manager.upsert_fingerprint(
                                employee_id, fingerprint_id, feature_data
                            )
                            if db_success:
                                self._show_message(t('msg_enroll_db_sync_success'))
                            else:
                                self._show_message(t('msg_enroll_db_sync_failed', db_msg), True)
                        else:
                            self._show_message(t('msg_enroll_feature_read_failed'), True)
                        
                        self._show_message("=" * 60)
                        self._show_message(t('msg_enroll_success_celebration', fingerprint_id, employee_id, employee_name))
                        self._show_message("=" * 60)
                        self._show_message("")
                        
                        self.root.after(500, self._prepare_next_enrollment)
                    else:
                        self._show_message(t('msg_enroll_mapping_failed'), True)
                        self.root.after(0, self._reenable_enroll_button)
                else:
                    self._show_message(t('msg_enroll_failed') + f": {msg}", True)
                    self.root.after(0, self._reenable_enroll_button)
                        
            except Exception as e:
                logger.error(f"登记异常: {e}")
                self._show_message(f"❌ {t('msg_enroll_failed')}: {e}", True)
                self.root.after(0, self._reenable_enroll_button)
        
        task_manager.submit_task("enroll", task, priority=TaskPriority.HIGH)
    
    def on_identify_buffer_click(self):
        """缓存区识别按钮点击"""
        def task():
            with self.operation_lock:
                self._show_message("")
                self._show_message("=" * 50)
                self._show_message(t('msg_identify_buffer_start'))
                self._show_message("=" * 50)
                
                success, fp_id, score, msg = device.identify_fingerprint(use_buffer=True)
                
                if success and fp_id:
                    mapping = config_mgr.get_mapping_by_fingerprint(fp_id)
                    if mapping:
                        self._show_message("")
                        self._show_message("✅" + "=" * 48)
                        self._show_message(t('msg_identify_match_result', fp_id, mapping['employeeId'], mapping['employeeName']))
                        self._show_message("✅" + "=" * 48)
                        self._show_message("")
                    else:
                        self._show_message(t('msg_identify_no_mapping', fp_id))
                else:
                    self._show_message(f"❌ {msg}", True)
        
        task_manager.submit_task("identify_buffer", task, priority=TaskPriority.HIGH)
    
    def on_identify_match_click(self):
        """遍历识别按钮点击"""
        def task():
            with self.operation_lock:
                self._show_message("")
                self._show_message("=" * 50)
                self._show_message(t('msg_identify_traverse_start'))
                self._show_message("=" * 50)
                
                success, fp_id, score, msg = device.identify_fingerprint(use_buffer=False)
                
                if success and fp_id:
                    mapping = config_mgr.get_mapping_by_fingerprint(fp_id)
                    if mapping:
                        self._show_message("")
                        self._show_message("✅" + "=" * 48)
                        self._show_message(t('msg_identify_match_result', fp_id, mapping['employeeId'], mapping['employeeName']))
                        self._show_message("✅" + "=" * 48)
                        self._show_message("")
                    else:
                        self._show_message(t('msg_identify_no_mapping', fp_id))
                else:
                    self._show_message(f"❌ {msg}", True)
        
        task_manager.submit_task("identify_match", task, priority=TaskPriority.HIGH)
    
    def on_show_list_click(self):
        """显示指纹列表"""
        def task():
            try:
                fp_ids = device.get_fingerprint_list()
                valid_mappings = config_mgr.get_valid_mappings()
                mappings = {}
                for m in valid_mappings:
                    mappings[m["fingerprintId"]] = m
                
                if not fp_ids:
                    self._show_message("📋 " + t('msg_buffer_no_templates'))
                    return
                
                self._show_message("")
                self._show_message("=" * 80)
                self._show_message(t('msg_list_header', len(fp_ids)))
                self._show_message("=" * 80)
                self._show_message("")
                
                header = f"{'ID':<5} {t('label_employee_id'):<20} {t('label_employee_name'):<20} {t('msg_list_associated')[:4]}..."
                self._show_message(header)
                self._show_message("-" * 80)
                
                for fp_id in fp_ids:
                    if fp_id in mappings:
                        m = mappings[fp_id]
                        line = f"{fp_id:<5} {m['employeeId']:<20} {m['employeeName']:<20} {t('msg_list_associated'):<10}"
                    else:
                        line = f"{fp_id:<5} {'-':<20} {'-':<20} {t('msg_list_unassociated'):<10}"
                    self._show_message(line)
                
                self._show_message("")
                self._show_message("=" * 80)
                self._show_message("")
                
                self.status_var.set(t('status_fingerprint_count', len(fp_ids)))
                
            except Exception as e:
                logger.error(f"显示列表异常: {e}")
                self._show_message(f"❌ {t('msg_get_list_success', 0)}: {e}", True)
        
        task_manager.submit_task("list", task)
    
    def on_delete_all_click(self):
        """删除所有指纹"""
        if not messagebox.askyesno(t('msg_warning'), t('msg_delete_all_confirm')):
            return
        
        def task():
            with self.operation_lock:
                self._show_message("")
                self._show_message("=" * 60)
                self._show_message(t('msg_delete_all_start'))
                self._show_message("=" * 60)
                
                self._show_message(t('msg_delete_all_step1'))
                success, msg = device.clear_fp_folder()
                if success:
                    self._show_message(t('msg_delete_all_step1_success'))
                else:
                    self._show_message(t('msg_delete_all_step1_failed', msg), True)
                
                self._show_message(t('msg_delete_all_step2'))
                config_mgr.clear_all_mappings()
                self._show_message(t('msg_delete_all_step2_success'))
                
                self._show_message(t('msg_delete_all_step3'))
                device.clear_buffer()
                self._show_message(t('msg_delete_all_step3_success'))
                
                self.root.after(0, self._generate_next_fingerprint_id)
                
                self._show_message("")
                self._show_message("=" * 60)
                self._show_message(t('msg_delete_all_complete'))
                self._show_message("=" * 60)
                self._show_message("")
                
                self.status_var.set(t('status_deleted_all'))
        
        task_manager.submit_task("delete_all", task, priority=TaskPriority.HIGH)
    
    def on_upload_to_db(self):
        """上传本地指纹到数据库"""
        def task():
            with self.operation_lock:
                self._show_message("")
                self._show_message("=" * 60)
                self._show_message(t('msg_upload_start'))
                self._show_message("=" * 60)
                
                fp_ids = device.get_fingerprint_list()
                if not fp_ids:
                    self._show_message(t('msg_upload_no_local'), True)
                    return
                
                valid_mappings = config_mgr.get_valid_mappings()
                mappings_by_id = {m["fingerprintId"]: m for m in valid_mappings}
                
                self._show_message(t('msg_upload_local_count', len(fp_ids)))
                
                success_count = 0
                fail_count = 0
                
                for fp_id in fp_ids:
                    feature_file = os.path.join(self.fp_dir, str(fp_id))
                    if not os.path.exists(feature_file):
                        self._show_message(t('msg_upload_file_not_exist', fp_id), True)
                        fail_count += 1
                        continue
                    
                    try:
                        with open(feature_file, 'rb') as f:
                            feature_data = f.read()
                        
                        if len(feature_data) != constants.FP_TEMPLATE_SIZE:
                            self._show_message(t('msg_upload_size_error', fp_id), True)
                            fail_count += 1
                            continue
                        
                        if fp_id in mappings_by_id:
                            card_no = mappings_by_id[fp_id]["employeeId"]
                        else:
                            card_no = f"UNKNOWN_{fp_id}"
                            self._show_message(t('msg_upload_no_mapping', fp_id, card_no), True)
                        
                        success, msg = db_manager.upsert_fingerprint(card_no, fp_id, feature_data)
                        if success:
                            success_count += 1
                            self._show_message(t('msg_upload_success', fp_id, card_no))
                        else:
                            fail_count += 1
                            self._show_message(t('msg_upload_failed', fp_id, msg), True)
                            
                    except Exception as e:
                        logger.error(f"上传指纹失败: {e}")
                        fail_count += 1
                        self._show_message(t('msg_upload_failed', fp_id, str(e)), True)
                
                self._show_message("")
                self._show_message("=" * 60)
                self._show_message(t('msg_upload_complete', success_count, fail_count))
                self._show_message("=" * 60)
                self._show_message("")
                
                self.status_var.set(t('status_upload_complete', success_count, fail_count))
        
        task_manager.submit_task("upload_to_db", task, priority=TaskPriority.HIGH)
    
    def on_download_from_db(self):
        """从数据库下载指纹"""
        def task():
            with self.operation_lock:
                records = db_manager.get_all_fingerprints()
                if not records:
                    self._show_message(t('msg_download_no_records'), True)
                    return
                
                if self.root and self.root.winfo_exists():
                    self.root.after(0, lambda: self._show_download_selection_window(records))
        
        task_manager.submit_task("query_db_for_download", task, priority=TaskPriority.HIGH)
    
    def _show_download_selection_window(self, records: List[Dict]):
        """显示下载选择窗口"""
        if not self.root or not self.root.winfo_exists():
            return
            
        select_window = tk.Toplevel(self.root)
        select_window.title(t('msg_download_window_title'))
        select_window.geometry("900x600")
        select_window.transient(self.root)
        select_window.grab_set()
        select_window.configure(bg='#2c3e50')
        
        select_window.update_idletasks()
        width = 900
        height = 600
        x = (select_window.winfo_screenwidth() // 2) - (width // 2)
        y = (select_window.winfo_screenheight() // 2) - (height // 2)
        select_window.geometry(f'{width}x{height}+{x}+{y}')
        
        main_frame = tk.Frame(select_window, bg='#2c3e50')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        title_frame = tk.Frame(main_frame, bg='#2c3e50')
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        title_label = tk.Label(
            title_frame,
            text="📥 " + t('msg_download_window_title'),
            font=('微软雅黑', 18, 'bold'),
            bg='#2c3e50',
            fg='white'
        )
        title_label.pack(side=tk.LEFT)
        
        close_btn = tk.Button(
            title_frame,
            text="✖",
            font=('Arial', 14, 'bold'),
            bg='#e74c3c',
            fg='white',
            width=3,
            height=1,
            bd=0,
            cursor='hand2',
            command=select_window.destroy
        )
        close_btn.pack(side=tk.RIGHT)
        
        info_frame = tk.Frame(main_frame, bg='#34495e', height=45)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        info_frame.pack_propagate(False)
        
        total_count = len(records)
        with_name_count = sum(1 for r in records if r.get('employee_name'))
        
        if with_name_count > 0:
            info_text = t('msg_download_info_with_name', total_count, with_name_count)
        else:
            info_text = t('msg_download_info', total_count)
        
        info_label = tk.Label(
            info_frame,
            text=info_text,
            font=('微软雅黑', 11),
            bg='#34495e',
            fg='#ecf0f1'
        )
        info_label.pack(pady=12)
        
        tree_frame = tk.Frame(main_frame, bg='white', relief=tk.GROOVE, bd=1)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        columns = ('fingerprint_id', 'card_no', 'employee_name')
        tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=18)
        
        tree.heading('fingerprint_id', text=t('msg_download_col_fingerprint_id'), anchor='center')
        tree.heading('card_no', text=t('msg_download_col_card_no'), anchor='center')
        tree.heading('employee_name', text=t('msg_download_col_employee_name'), anchor='center')
        
        tree.column('fingerprint_id', width=100, anchor='center')
        tree.column('card_no', width=350, anchor='center')
        tree.column('employee_name', width=350, anchor='center')
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        for record in records:
            fp_id = record['fingerprint_id']
            card_no = str(record['card_no'])
            employee_name = record.get('employee_name', '') or t('msg_list_unassociated')
            
            tags = ()
            if employee_name != t('msg_list_unassociated'):
                tags = ('has_name',)
            
            tree.insert('', 'end', values=(fp_id, card_no, employee_name), tags=tags)
        
        tree.tag_configure('has_name', foreground='#27ae60')
        
        bottom_frame = tk.Frame(main_frame, bg='#2c3e50', height=55)
        bottom_frame.pack(fill=tk.X, pady=(10, 0))
        bottom_frame.pack_propagate(False)
        
        left_placeholder = tk.Frame(bottom_frame, bg='#2c3e50')
        left_placeholder.pack(side=tk.LEFT, expand=True)
        
        right_btn_frame = tk.Frame(bottom_frame, bg='#2c3e50')
        right_btn_frame.pack(side=tk.RIGHT)
        
        download_all_btn = tk.Button(
            right_btn_frame,
            text=t('msg_download_btn_all'),
            command=lambda: self._do_download_all(records, select_window),
            bg='#27ae60',
            fg='white',
            font=('微软雅黑', 11, 'bold'),
            width=14,
            height=1,
            cursor='hand2',
            activebackground='#229954'
        )
        download_all_btn.pack(side=tk.LEFT, padx=8)
        
        cancel_btn = tk.Button(
            right_btn_frame,
            text=t('msg_download_btn_cancel'),
            command=select_window.destroy,
            bg='#95a5a6',
            fg='white',
            font=('微软雅黑', 10),
            width=8,
            height=1,
            cursor='hand2',
            activebackground='#7f8c8d'
        )
        cancel_btn.pack(side=tk.LEFT, padx=5)
        
        tip_label = tk.Label(
            bottom_frame,
            text=t('msg_download_tip'),
            font=('微软雅黑', 9),
            bg='#2c3e50',
            fg='#95a5a6'
        )
        tip_label.pack(side=tk.LEFT, padx=10)
    
    def _do_download_all(self, records: List[Dict], window: tk.Toplevel):
        """下载全部指纹"""
        if not records:
            messagebox.showwarning(t('msg_warning'), t('msg_download_no_records'))
            return
        
        result = messagebox.askyesno(
            t('msg_warning'),
            t('msg_download_confirm', len(records)),
            icon='warning'
        )
        if not result:
            return
        
        window.destroy()
        
        def download_task():
            with self.operation_lock:
                self._show_message("")
                self._show_message("=" * 70)
                self._show_message(t('msg_download_start', len(records)))
                self._show_message("=" * 70)
                
                self._show_message(t('msg_download_step1'))
                success, msg = device.clear_fp_folder()
                if not success:
                    self._show_message(t('msg_download_step1_failed', msg), True)
                    return
                
                self._show_message(t('msg_download_step2'))
                config_mgr.clear_all_mappings()
                
                self._show_message(t('msg_download_step3'))
                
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
                        self._show_message(t('msg_download_write_success', fp_id, card_no, employee_name))
                    else:
                        fail_count += 1
                        self._show_message(t('msg_download_write_failed', fp_id, msg), True)
                
                if mappings_to_save:
                    self._show_message(t('msg_download_step4'))
                    if config_mgr.add_mappings_batch(mappings_to_save):
                        self._show_message(t('msg_download_mapping_success', len(mappings_to_save)))
                    else:
                        self._show_message(t('msg_download_mapping_failed'), True)
                
                self._show_message(t('msg_download_step5'))
                device.clear_buffer()
                if device.warmup_buffer():
                    self._show_message(t('msg_download_buffer_reload_success'))
                else:
                    self._show_message(t('msg_download_buffer_reload_failed'), True)
                
                self._show_message("")
                self._show_message("=" * 70)
                self._show_message(t('msg_download_complete', success_count, fail_count))
                self._show_message("=" * 70)
                self._show_message("")
                
                if self.root and self.root.winfo_exists():
                    self.root.after(0, self._generate_next_fingerprint_id)
                self.status_var.set(t('status_download_complete', success_count, fail_count))
        
        task_manager.submit_task("download_all_from_db", download_task, priority=TaskPriority.HIGH)
    
    def on_get_image_click(self):
        """获取指纹图像"""
        def task():
            with self.operation_lock:
                if device.device_handle == 0 and not device.open_device():
                    self._show_message(t('msg_connect_failed'), True)
                    return
                
                self._show_message("")
                self._show_message("=" * 50)
                self._show_message("📷 开始获取指纹图像，请按手指...")
                self._show_message("=" * 50)
                
                image_buffer = bytearray(constants.MAX_BITMAP_BASE64_SIZE)
                image_len = [0]
                
                last_state = None
                
                while True:
                    state_code = Fpsdk.get_image(device.device_handle, image_buffer, image_len)
                    
                    if state_code == constants.RT_NEED_FIRST_SWEEP and state_code != last_state:
                        self._show_message("👉 " + t('fingerprint_identify_press'))
                        last_state = state_code
                    elif state_code == constants.RT_NEED_RELEASE_FINGER and state_code != last_state:
                        self._show_message("👆 " + t('fingerprint_identify_release'))
                        last_state = state_code
                    elif state_code == constants.RT_BAD_QUALITY and state_code != last_state:
                        self._show_message("⚠️ " + t('fingerprint_identify_bad_quality'))
                        last_state = state_code
                    elif state_code == constants.RT_SUCCESS:
                        filename = f"fingerprint_{datetime.now().strftime('%Y%m%d_%H%M%S')}.bmp"
                        filepath = os.path.join(self.fbmp_dir, filename)
                        with open(filepath, 'wb') as f:
                            f.write(bytes(image_buffer[:image_len[0]]))
                        self._show_message("")
                        self._show_message("✅" + "=" * 48)
                        self._show_message(f"✅ 获取图像成功!")
                        self._show_message(f"   文件名: {filename}")
                        self._show_message(f"   路径: {filepath}")
                        self._show_message(f"   大小: {image_len[0]} 字节")
                        self._show_message("✅" + "=" * 48)
                        self._show_message("")
                        break
                    elif state_code == constants.RT_FP_CANCEL:
                        self._show_message("❌ " + t('msg_identify_cancel'))
                        break
                    elif state_code == constants.RT_FAIL:
                        self._show_message("❌ " + t('msg_identify_failed'))
                        break
                    
                    time.sleep(0.03)
        
        task_manager.submit_task("get_image", task, priority=TaskPriority.HIGH)
    
    def query_user_table(self):
        """查询用户表"""
        try:
            if not self.root or not self.root.winfo_exists():
                return
                
            select_window = tk.Toplevel(self.root)
            select_window.title(t('msg_query_user_window_title'))
            select_window.geometry("600x400")
            select_window.transient(self.root)
            select_window.grab_set()
            
            frame = tk.Frame(select_window)
            frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            
            scrollbar = ttk.Scrollbar(frame)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            
            columns = ('card_no', 'user_name')
            tree = ttk.Treeview(frame, columns=columns, show='headings', 
                                yscrollcommand=scrollbar.set)
            
            tree.heading('card_no', text=t('msg_query_user_col_card_no'))
            tree.heading('user_name', text=t('msg_query_user_col_name'))
            tree.column('card_no', width=150)
            tree.column('user_name', width=150)
            
            tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.config(command=tree.yview)
            
            tree.bind('<Double-1>', lambda e: self._select_user(tree, select_window))
            
            btn_frame = tk.Frame(select_window)
            btn_frame.pack(fill=tk.X, padx=10, pady=10)
            
            tk.Button(btn_frame, text=t('msg_query_user_btn_select'), 
                    command=lambda: self._select_user(tree, select_window),
                    font=('Arial', 12), bg='lightgreen').pack(side=tk.LEFT, padx=5)
            
            tk.Button(btn_frame, text=t('msg_query_user_btn_cancel'), 
                    command=select_window.destroy,
                    font=('Arial', 12), bg='lightcoral').pack(side=tk.LEFT, padx=5)
            
            sql = """
                SELECT 
                    CONCAT(card_no) as card_no,
                    user_name
                FROM sys_st_user 
                WHERE (sys_st_user.is_delete is null or sys_st_user.is_delete != 1)
                ORDER BY user_id
            """
            
            success, users, msg = db_manager.execute(sql)
            
            if not success:
                messagebox.showerror(t('msg_error'), t('msg_query_user_error', msg))
                logger.error(f"查询用户表失败: {msg}")
                return
            
            logger.info(f"查询到 {len(users)} 条用户记录")
            
            for user in users:
                card_no = str(user['card_no'])
                user_name = str(user['user_name'])
                tree.insert('', 'end', values=(card_no, user_name))
            
        except Exception as e:
            messagebox.showerror(t('msg_error'), f"打开选择窗口失败: {e}")
            logger.error(f"打开选择窗口失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    def _select_user(self, tree, window):
        """选择用户"""
        selection = tree.selection()
        if selection:
            item_id = selection[0]
            card_no = tree.set(item_id, 'card_no')
            user_name = tree.set(item_id, 'user_name')
            
            logger.info(f"选择的 card_no: '{card_no}', 类型={type(card_no)}, 长度={len(card_no)}")
            
            self.employee_id_var.set(card_no)
            self.employee_name_var.set(user_name)
            
            logger.info(f"设置后 employee_id_var: '{self.employee_id_var.get()}'")
            
            window.destroy()
            self._show_message(t('msg_select_user', card_no, user_name))

    # ========== 其他界面方法 ==========
    
    def clear_display(self):
        """清空显示区域"""
        if self.text_display:
            self.text_display.delete(1.0, tk.END)
            self._show_message(t('msg_clear_display'))
    
    def show_about(self):
        """关于信息"""
        platform_info = platform_utils.get_platform_info()
        about_text = f"""{t('app_title')} - GUI {t('msg_about_title')}

版本: 2.1.0

{t('platform_info')}:
  {t('os')}: {platform_info['system']}
  {t('architecture')}: {platform_info['machine']}
  Python: {platform_info['python_version'].split()[0]}

{t('features')}:
• {t('menu_connect')}/{t('menu_close')}
• {t('btn_enroll')}（{t('label_employee_id')}映射，{t('msg_enroll_db_sync_success')}）
• {t('btn_identify')}：
  - {t('msg_identify_buffer_start')}
  - {t('msg_identify_traverse_start')}
• {t('btn_list')}/{t('btn_delete_all')}
• 指纹图像获取
• {t('db_sync')}：
  - {t('btn_upload_db')}
  - {t('btn_download_db')}（支持多选、分页、{t('msg_download_col_employee_name')}）
• {t('two_modes')}：
  - {t('free_mode')}：{t('msg_mode_switch_free')}
  - {t('service_mode')}：{t('msg_mode_switch_service')}

{t('based_on')} {t('fingerprint_sdk')}
"""
        messagebox.showinfo(t('msg_about_title'), about_text)
    
    def on_closing(self):
        """窗口关闭事件"""
        if messagebox.askokcancel(t('msg_info'), t('msg_exit_confirm')):
            logger.info("用户请求退出系统")
            self.running = False
            
            # 先停止服务模式，避免后续更新
            self.service_running = False
            if self.service_thread:
                logger.info("等待服务模式线程退出...")
                self.service_thread.join(timeout=2.0)
            
            self.text_queue.stop()
            self.cleanup()
            
            # 销毁窗口
            if self.root:
                self.root.quit()
                self.root.destroy()
    
    def cleanup(self):
        """清理资源"""
        try:
            logger.info("开始清理资源...")
            
            # 先停止服务模式线程
            self.service_running = False
            if self.service_thread:
                logger.info("等待服务模式线程退出...")
                self.service_thread.join(timeout=3.0)
                if self.service_thread.is_alive():
                    logger.warning("服务模式线程未能退出，强制忽略")
                self.service_thread = None
            
            # 关闭任务管理器
            task_manager.shutdown()
            
            # 取消所有定时器
            timer_manager.cancel_all_timers()
            
            # 关闭数据库连接
            db_manager.close()
            
            # 关闭设备
            device.close_device()
            
            # 停止文本队列
            self.text_queue.stop()
            
            logger.info("资源清理完成")
        except Exception as e:
            logger.error(f"清理资源异常: {e}")
    
    def handle_ctrl_c(self, event):
        """Ctrl+C处理"""
        self.on_closing()
    
    def handle_ctrl_v(self, event):
        """Ctrl+V处理（全屏切换）"""
        try:
            if self.root and self.root.winfo_exists():
                is_fullscreen = self.root.attributes('-fullscreen')
                self.root.attributes('-fullscreen', not is_fullscreen)
        except Exception as e:
            logger.error(f"全屏切换失败: {e}")
    
    def run(self):
        """运行主循环"""
        try:
            self.init_ui()
            self.root.mainloop()
        except Exception as e:
            logger.error(f"GUI运行异常: {e}")
            raise
        finally:
            self.cleanup()
            logger.info("GUI已退出")


if __name__ == "__main__":
    from logger import setup_logger
    setup_logger('ST-FP-GUI')
    
    gui = FingerprintGUI()
    gui.run()