# database.py
"""
数据库操作模块 - 负责指纹数据的数据库交互
"""
import pymysql
import os
import threading
from typing import Optional, List, Dict, Any, Tuple
from logger import get_child_logger
from text_queue import get_text_queue
from platform_utils import platform_utils

logger = get_child_logger('database')
_text_queue = get_text_queue()


def _show_message(msg: str, is_error: bool = False):
    """显示消息到GUI"""
    prefix = "❌ " if is_error else "✅ "
    _text_queue.put(f"{prefix}[DB] {msg}\n")


# ===========================================================================
#  MySQL错误码常量定义
# ===========================================================================
class MySQLErrorCode:
    """MySQL常见错误码"""
    # 连接相关错误
    CONNECTION_REFUSED = 2003      # 无法连接到服务器
    CANNOT_CONNECT = 2002          # 无法连接
    SERVER_GONE = 2006             # 服务器已断开
    CONNECTION_ERROR = 2005        # 连接错误
    
    # 认证相关错误
    ACCESS_DENIED = 1045           # 访问被拒绝
    DBACCESS_DENIED = 1044         # 数据库访问被拒绝
    
    # 表/数据库相关错误
    DB_NOT_EXISTS = 1049           # 数据库不存在
    TABLE_NOT_EXISTS = 1146        # 表不存在
    
    # 重复/约束错误
    DUPLICATE_KEY = 1062           # 重复键
    FOREIGN_KEY_FAIL = 1451        # 外键约束失败
    
    # 语法/字段错误
    BAD_FIELD = 1054               # 未知字段
    SYNTAX_ERROR = 1064            # 语法错误
    
    # 字符集/校对规则错误
    COLLATION_MISMATCH = 1267      # 字符集校对规则不匹配
    
    # 锁/死锁错误
    LOCK_WAIT_TIMEOUT = 1205       # 锁等待超时
    DEADLOCK = 1213                # 死锁
    
    # 其他
    TOO_MANY_CONNECTIONS = 1040    # 连接数过多
    LOCK_TABLE_FULL = 1206         # 锁表已满


class DatabaseManager:
    """数据库管理器 - 单例模式"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(DatabaseManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        # ===========================================================================
        #  数据库配置（可从配置文件读取）
        # ===========================================================================
        self._config = {
            'host': os.environ.get('FP_DB_HOST', '127.0.0.1'),
            'port': int(os.environ.get('FP_DB_PORT', '3306')),
            'user': os.environ.get('FP_DB_USER', 'root'),
            'password': os.environ.get('FP_DB_PASSWORD', ''),
            'database': os.environ.get('FP_DB_NAME', 'sharptoolsdb'),
            'charset': 'utf8mb4',
            'cursorclass': pymysql.cursors.DictCursor,
            'connect_timeout': 10,
            'autocommit': True
        }
        
        # ========== 跨平台数据库配置调整 ==========
        if platform_utils.is_windows:
            # Windows 下连接超时时间适当延长
            self._config['connect_timeout'] = 15
            logger.info("Windows 平台: 连接超时设置为 15 秒")
        
        self._connection_lock = threading.RLock()
        self._connection: Optional[pymysql.Connection] = None
        
        logger.info("DatabaseManager初始化完成")
    
    # ===========================================================================
    #  获取数据库连接（带重试和错误处理）
    # ===========================================================================
    def get_connection(self) -> Optional[pymysql.Connection]:
        """获取数据库连接（线程安全）"""
        with self._connection_lock:
            try:
                # 检查现有连接是否有效
                if self._connection is not None:
                    try:
                        self._connection.ping(reconnect=False)
                        return self._connection
                    except Exception:
                        # 连接无效，关闭后重新创建
                        try:
                            self._connection.close()
                        except:
                            pass
                        self._connection = None
                
                # 创建新连接
                self._connection = pymysql.connect(**self._config)
                logger.info("数据库连接成功")
                return self._connection
                
            except pymysql.Error as e:
                self._handle_db_error(e, "获取数据库连接")
                return None
    
    # ===========================================================================
    #  数据库错误处理函数
    # ===========================================================================
    def _handle_db_error(self, e: pymysql.Error, operation: str):
        """处理数据库错误"""
        error_code = e.args[0] if e.args else 0
        error_msg = e.args[1] if len(e.args) > 1 else str(e)
        
        # 错误码映射
        error_messages = {
            MySQLErrorCode.CONNECTION_REFUSED: "连接被拒绝，请检查MySQL服务是否运行",
            MySQLErrorCode.CANNOT_CONNECT: "无法连接到数据库服务器",
            MySQLErrorCode.SERVER_GONE: "数据库服务器已断开连接",
            MySQLErrorCode.ACCESS_DENIED: "用户名或密码错误",
            MySQLErrorCode.DB_NOT_EXISTS: "数据库不存在",
            MySQLErrorCode.TABLE_NOT_EXISTS: "表不存在，请先创建表",
            MySQLErrorCode.DUPLICATE_KEY: "数据重复",
            MySQLErrorCode.COLLATION_MISMATCH: "字符集校对规则不匹配，请检查表字符集设置",
            MySQLErrorCode.LOCK_WAIT_TIMEOUT: "锁等待超时，请稍后重试",
            MySQLErrorCode.DEADLOCK: "死锁发生，已自动回滚",
            MySQLErrorCode.TOO_MANY_CONNECTIONS: "数据库连接数过多",
        }
        
        friendly_msg = error_messages.get(error_code, f"数据库错误: {error_msg}")
        logger.error(f"{operation} 失败 - 错误码 {error_code}: {friendly_msg}")
        _show_message(f"{operation} 失败: {friendly_msg}", True)
    
    # =========================================================================
    #  执行SQL（带错误处理和重试）
    # =========================================================================
    def execute(self, sql: str, params: tuple = None, retry: int = 2) -> Tuple[bool, Any, str]:
        """
        执行SQL语句（带错误处理和重试）
        返回: (success, result, message)
        """
        last_error = None
        
        for attempt in range(retry):
            conn = self.get_connection()
            if conn is None:
                return False, None, "无法获取数据库连接"
            
            cursor = None
            try:
                cursor = conn.cursor()
                cursor.execute(sql, params or ())
                
                # 如果是SELECT语句，返回所有结果
                if sql.strip().upper().startswith('SELECT'):
                    result = cursor.fetchall()
                    return True, result, "查询成功"
                else:
                    # INSERT/UPDATE/DELETE，提交事务
                    conn.commit()
                    affected = cursor.rowcount
                    return True, affected, f"操作成功，影响 {affected} 行"
                    
            except pymysql.Error as e:
                last_error = e
                self._handle_db_error(e, f"执行SQL (尝试 {attempt + 1}/{retry})")
                if conn:
                    try:
                        conn.rollback()
                    except:
                        pass
                
                # 对于某些错误，不需要重试
                if e.args[0] in [MySQLErrorCode.DUPLICATE_KEY, 
                                  MySQLErrorCode.SYNTAX_ERROR,
                                  MySQLErrorCode.BAD_FIELD,
                                  MySQLErrorCode.COLLATION_MISMATCH]:
                    break
                    
            except Exception as e:
                last_error = e
                logger.error(f"执行SQL异常: {e}")
                break
                
            finally:
                if cursor:
                    cursor.close()
        
        return False, None, str(last_error) if last_error else "操作失败"
    
    # ===========================================================================
    #  插入或更新指纹记录
    # ===========================================================================
    def upsert_fingerprint(self, card_no: str, fingerprint_id: int, feature: bytes) -> Tuple[bool, str]:
        """
        插入或更新指纹记录
        存在则更新，不存在则插入
        返回: (success, message)
        """
        sql = """
            INSERT INTO sys_st_fingerprint (card_no, fingerprint_id, feature)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE
                card_no = VALUES(card_no),
                feature = VALUES(feature)
        """
        success, result, msg = self.execute(sql, (card_no, fingerprint_id, feature))
        
        if success:
            if result > 0:
                _show_message(f"指纹 ID={fingerprint_id} 已更新")
            else:
                _show_message(f"指纹 ID={fingerprint_id} 已插入")
        else:
            _show_message(f"保存指纹 ID={fingerprint_id} 失败: {msg}", True)
        
        return success, msg
    
    # ===========================================================================
    #  获取所有指纹记录（优化联合查询，使用 CAST 处理数据类型）
    # ===========================================================================
    def get_all_fingerprints(self) -> List[Dict[str, Any]]:
        """获取所有指纹记录（联合查询获取姓名）"""
        # ===========================================================================
        #  使用 CAST 转换数据类型，处理字符集问题
        # 同时添加调试输出，显示每条记录的 card_no 和匹配情况
        # ===========================================================================
        
        # 首先获取所有指纹记录，不关联用户表
        sql_fingerprints = "SELECT id, card_no, fingerprint_id, feature FROM sys_st_fingerprint ORDER BY fingerprint_id"
        success, fingerprints, msg = self.execute(sql_fingerprints)
        
        if not success:
            _show_message(f"获取指纹记录失败: {msg}", True)
            return []
        
        if not fingerprints:
            return []
        
        # 收集所有 card_no
        card_nos = list(set([f['card_no'] for f in fingerprints]))
        
        # 查询用户表获取姓名
        if card_nos:
            # 使用参数化查询，避免 SQL 注入
            placeholders = ','.join(['%s'] * len(card_nos))
            sql_users = f"""
                SELECT card_no, user_name 
                FROM sys_st_user 
                WHERE card_no IN ({placeholders})
            """
            success, users, msg = self.execute(sql_users, tuple(card_nos))
            
            if success:
                # 构建 card_no -> user_name 映射
                name_map = {u['card_no']: u['user_name'] for u in users}
                _show_message(f"用户表查询成功，找到 {len(name_map)} 个匹配的职员")
                
                # 调试：显示哪些 card_no 没有匹配
                for f in fingerprints:
                    card_no = f['card_no']
                    if card_no not in name_map:
                        logger.debug(f"指纹 ID={f['fingerprint_id']}, card_no='{card_no}' 未在用户表中找到匹配")
                        _show_message(f"⚠️ 指纹 ID={f['fingerprint_id']}, 职员ID='{card_no}' 未找到姓名", True)
            else:
                name_map = {}
                _show_message(f"查询用户表失败: {msg}", True)
        else:
            name_map = {}
        
        # 合并结果
        result = []
        for f in fingerprints:
            result.append({
                'id': f['id'],
                'card_no': f['card_no'],
                'fingerprint_id': f['fingerprint_id'],
                'feature': f['feature'],
                'employee_name': name_map.get(f['card_no'], '')
            })
        
        _show_message(f"获取指纹记录成功，共 {len(result)} 条")
        return result
    
    # ===========================================================================
    #  获取指定指纹记录（联合查询获取姓名）
    # ===========================================================================
    def get_fingerprint_by_id(self, fingerprint_id: int) -> Optional[Dict[str, Any]]:
        """根据指纹ID获取记录（联合查询获取姓名）"""
        sql = """
            SELECT 
                f.id, 
                f.card_no, 
                f.fingerprint_id, 
                f.feature,
                COALESCE(u.user_name, '') as employee_name
            FROM sys_st_fingerprint f
            LEFT JOIN sys_st_user u ON CAST(f.card_no AS CHAR) = CAST(u.card_no AS CHAR)
            WHERE f.fingerprint_id = %s and (sys_st_user.is_delete is null or sys_st_user.is_delete != 1)
        """
        success, result, msg = self.execute(sql, (fingerprint_id,))
        
        if success and result:
            return result[0]
        return None
    
    # ===========================================================================
    #  删除所有指纹记录
    # ===========================================================================
    def delete_all_fingerprints(self) -> Tuple[bool, str]:
        """删除所有指纹记录（用于下载前清空）"""
        sql = "TRUNCATE TABLE sys_st_fingerprint"
        success, result, msg = self.execute(sql)
        
        if success:
            _show_message("已清空数据库指纹表")
        else:
            _show_message(f"清空数据库指纹表失败: {msg}", True)
        
        return success, msg
    
    # ===========================================================================
    #  检查指纹ID是否存在
    # ===========================================================================
    def fingerprint_exists(self, fingerprint_id: int) -> bool:
        """检查指纹ID是否存在"""
        sql = "SELECT COUNT(*) as cnt FROM sys_st_fingerprint WHERE fingerprint_id = %s"
        success, result, msg = self.execute(sql, (fingerprint_id,))
        
        if success and result:
            return result[0]['cnt'] > 0
        return False
    
    # ===========================================================================
    #  批量插入或更新指纹记录
    # ===========================================================================
    def batch_upsert_fingerprints(self, records: List[Tuple[str, int, bytes]]) -> Tuple[bool, int, str]:
        """
        批量插入或更新指纹记录
        records: [(card_no, fingerprint_id, feature), ...]
        返回: (success, success_count, message)
        """
        if not records:
            return True, 0, "无数据需要处理"
        
        success_count = 0
        failed_count = 0
        
        for card_no, fingerprint_id, feature in records:
            success, msg = self.upsert_fingerprint(card_no, fingerprint_id, feature)
            if success:
                success_count += 1
            else:
                failed_count += 1
                logger.error(f"批量上传失败: ID={fingerprint_id}, {msg}")
        
        total = len(records)
        _show_message(f"批量上传完成: 成功 {success_count}/{total}, 失败 {failed_count}")
        
        return failed_count == 0, success_count, f"成功{success_count}，失败{failed_count}"
    
    # ===========================================================================
    #  添加方法 - 获取所有职员信息
    # ===========================================================================

    def get_all_users(self) -> List[Dict[str, Any]]:
        """获取所有用户信息（用于调试）- 确保返回字符串类型"""
        # 使用 CONCAT 强制返回字符串，避免 pymysql 自动转换数字
        sql = """
            SELECT 
                CONCAT(card_no) as card_no, 
                user_name 
            FROM sys_st_user 
            WHERE (sys_st_user.is_delete is null or sys_st_user.is_delete != 1)
            ORDER BY card_no
        """
        success, result, msg = self.execute(sql)
        
        if success:
            # 确保所有 card_no 都是字符串类型
            for row in result:
                row['card_no'] = str(row['card_no'])
            _show_message(f"获取用户信息成功，共 {len(result)} 条")
            logger.info(f"get_all_users 返回 {len(result)} 条记录")
            # 调试：打印前几条记录
            for i, row in enumerate(result[:3]):
                logger.info(f"用户 {i+1}: card_no='{row['card_no']}', 长度={len(row['card_no'])}")
            return result
        else:
            _show_message(f"获取用户信息失败: {msg}", True)
            return []   
    
    # ===========================================================================
    #  关闭数据库连接
    # ===========================================================================
    def close(self):
        """关闭数据库连接"""
        with self._connection_lock:
            if self._connection:
                try:
                    self._connection.close()
                    logger.info("数据库连接已关闭")
                except Exception as e:
                    logger.error(f"关闭数据库连接失败: {e}")
                finally:
                    self._connection = None


# 全局实例
db_manager = DatabaseManager()