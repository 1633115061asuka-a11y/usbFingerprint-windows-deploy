import ctypes
from ctypes import c_int, c_char_p, c_ubyte, c_void_p, POINTER
import struct
import platform
from pathlib import Path
from .constants import constants

_PRELOADED_SDK_LIBS = []


class Fpsdk:

    fp_buffer = (c_ubyte * constants.FP_TEMPLATE_SIZE)()
    image_buffer = (c_ubyte * constants.MAX_BITMAP_BASE64_SIZE)()

    @staticmethod
    def set_device_type(dev_type):
        """
        设置设备类型

        参数:
        dev_type (int): 设备类型，取值0或者1，默认0。其中0表示：usb-scsi；1表示：usb-串口

        返回:
        void: 无返回值
        """
        # 函数实现
        fpsdk_lib.FP_SetDeviceType(dev_type)

    @staticmethod
    def get_device_type():
        """
        获取设备类型

        参数:
        void : 无参数

        返回:
        int: 返回设备类型，0表示：usb-scsi；1表示：usb-串口
        """
        # 函数实现
        return fpsdk_lib.FP_GetDeviceType()

    @staticmethod
    def device_count():
        """
        获取当前接入电脑的指纹设备数量

        参数:
        void : 无参数

        返回:
        int: 返回设备数量
        """
        return fpsdk_lib.FP_DeviceCount()

    @staticmethod
    def open_device(dev_index):
        """
        打开指定序号的指纹设备

        参数:
        dev_index (int): 插入电脑的指纹设备序号，从0开始。当取值-1时，表示忽略序号，打开第一个可用的指纹设备。

        返回:
        int: 返回设备句柄
        """
        return fpsdk_lib.FP_OpenDevice(dev_index)

    @staticmethod
    def close_device(dev_handle):
        """
        关闭指定的指纹设备

        参数:
        dev_handle (int): 设备句柄，由open_device返回

        返回:
        int: 返回状态码，返回RT_SUCCESS或RT_FAIL
        """
        return fpsdk_lib.FP_CloseDevice(dev_handle)

    @staticmethod
    def enroll(dev_handle, buffer, len):
        """
        登记指纹，按三次手指完成一次指纹登记

        参数:
        dev_handle (int): 设备句柄，由open_device返回
        buffer (bytearray): 返回登记的指纹模板数据
        len (int): 返回登记的指纹模板数据长度

        返回:
        int: 返回状态码
        常见返回值有：
 *      -1: 默认返回值，不需处理
 *      RT_SUCCESS：登记指纹成功，此时templateBuffer和templateLen的值有效
 *      RT_NEED_FIRST_SWEEP：请用户按第一次手指
 *      RT_NEED_SECOND_SWEEP：请用户按第二次手指
 *      RT_NEED_THIRD_SWEEP：请用户按第三次手指
 *      RT_NEED_RELEASE_FINGER：请用户移开手指
 *      RT_BAD_QUALITY：指纹质量低，需继续采集
 *      RT_FP_CANCEL：当前任务被取消，此时应该退出循环体，让出指纹设备
        """
        template_len = c_int(0)
        ret = fpsdk_lib.FP_Enroll(dev_handle, POINTER(c_ubyte)(
            Fpsdk.fp_buffer), POINTER(c_int)(template_len))
        if ret == constants.RT_SUCCESS:
            len[0] = template_len.value
            tmp = bytes(Fpsdk.fp_buffer)
            for i in range(len[0]):
                buffer[i] = tmp[i]

        return ret

    @staticmethod
    def get_feature(dev_handle, buffer, len):
        """
        实时获取用户指纹特征

        参数:
        dev_handle (int): 设备句柄，由open_device返回
        buffer (bytearray): 返回的指纹特征数据
        len [int]: 返回的指纹特征数据长度

        返回:
        int: 返回状态码
        常见返回值有：
 *      -1: 默认返回值，不需处理
 *      RT_SUCCESS：登记指纹成功，此时featureBuffer和featureLen的值有效
 *      RT_BAD_QUALITY：指纹质量低，需继续采集
 *      RT_FP_CANCEL：当前任务被取消，此时应该退出循环体，让出指纹设备
        """
        feature_len = c_int(0)
        ret = fpsdk_lib.FP_GetFeature(dev_handle, POINTER(
            c_ubyte)(Fpsdk.fp_buffer), POINTER(c_int)(feature_len))
        if ret == constants.RT_SUCCESS:
            len[0] = feature_len.value
            tmp = bytes(Fpsdk.fp_buffer)
            for i in range(len[0]):
                buffer[i] = tmp[i]

        return ret

    @staticmethod
    def get_image(dev_handle, buffer, len):
        """
        实时获取用户指纹图像，图像格式为位图。

        参数:
        dev_handle (int): 设备句柄，由open_device返回
        buffer (bytearray): 返回的指纹图像数据
        len [int]: 返回的指纹图像数据长度

        返回:
        int: 返回状态码
        常见返回值有：
 *      -1: 默认返回值，不需处理
 *      RT_SUCCESS：登记指纹成功，此时featureBuffer和featureLen的值有效
 *      RT_BAD_QUALITY：指纹质量低，需继续采集
 *      RT_FP_CANCEL：当前任务被取消，此时应该退出循环体，让出指纹设备
        """
        image_len = c_int(0)
        ret = fpsdk_lib.FP_GetImage(dev_handle, POINTER(c_ubyte)(
            Fpsdk.image_buffer), POINTER(c_int)(image_len))
        if ret == constants.RT_SUCCESS:
            len[0] = image_len.value
            tmp = bytes(Fpsdk.image_buffer)
            for i in range(len[0]):
                buffer[i] = tmp[i]

        return ret

    @staticmethod
    def set_parameter(dev_handle, param_id, param_value):
        """
        设置指纹设备参数

        参数:
        dev_handle (int): 设备句柄，由open_device返回
        param_id (int): 参数ID, 目前的参数有：
            CNF_SECLEVEL：设备安全级别的设置
        param_value (int): 参数对应的值
            CNF_SECLEVEL：设备安全级别的值，默认为3，取值范围3、4、5

        返回:
        int: 返回状态码，返回RT_SUCCESS或RT_FAIL
        """
        return fpsdk_lib.FP_SetParameter(dev_handle, param_id, param_value)

    @staticmethod
    def get_parameter(dev_handle, param_id, param_value):
        """
        获取指纹设备的参数

        参数:
        dev_handle (int): 设备句柄，由open_device返回
        param_id (int): 参数ID, 目前的参数有：
            CNF_SECLEVEL：设备安全级别的设置
        param_value (int): 参数对应的值

        返回:
        int: 返回状态码，返回RT_SUCCESS或RT_FAIL
        """
        tmp_param_value = c_int(0)
        ret = fpsdk_lib.FP_GetParameter(
            dev_handle, param_id, POINTER(c_int)(tmp_param_value))

        if ret == constants.RT_SUCCESS:
            param_value[0] = tmp_param_value.value

        return ret

    @staticmethod
    def get_device_sn(dev_handle):
        """
        获取指纹设备编号

        参数:
        dev_handle (int): 设备句柄，由open_device返回

        返回:
        str: 返回设备编号
        """
        sn_buffer = (c_ubyte * 32)()
        sn_len = c_int(0)
        ret = fpsdk_lib.FP_GetDeviceSn(dev_handle, POINTER(
            c_ubyte)(sn_buffer), POINTER(c_int)(sn_len))
        if ret == constants.RT_SUCCESS:
            len = sn_len.value
            tmp = bytes(sn_buffer)
            sn = bytearray(len)
            for i in range(len):
                sn[i] = tmp[i]
            return sn.decode()
        else:
            return ""

    @staticmethod
    def buf_create():
        """
        在内存创建缓存区，用于运行时存储指纹模板和匹配指纹。程序退出时，缓存区里的指纹模板会被清空。

        参数:
        void : 无参数

        返回:
        int: 缓存区编号
        """
        return fpsdk_lib.FP_BufCreate()

    @staticmethod
    def buf_free(buf_handle):
        """
        释放缓存

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回

        返回:
        void: 无返回值
        """
        fpsdk_lib.FP_BufFree(buf_handle)

    @staticmethod
    def buf_set_parameter(buf_handle, param_id, param_value):
        """
        设置缓存的参数

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回
        param_id (int): 缓存参数id
        param_value (int): 缓存参数值

        返回:
        void: 无返回值
        """
        fpsdk_lib.FP_BufSetParameter(buf_handle, param_id, param_value)

    @staticmethod
    def buf_get_parameter(buf_handle, param_id, param_value):
        """
        获取缓存的参数

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回
        param_id (int): 缓存参数id
        param_value [int]: 返回的缓存参数值

        返回:
        void: 无返回值
        """
        tmp_param_value = c_int(0)
        fpsdk_lib.FP_BufGetParameter(
            buf_handle, param_id, POINTER(c_int)(tmp_param_value))
        param_value[0] = tmp_param_value.value

    @staticmethod
    def buf_add(buf_handle, buf_id, buffer, len):
        """
        向缓存区添加指纹模板

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回
        buf_id (int): 指纹模板ID
        buffer (bytearray): 指纹模板数据
        len (int): 指纹模板数据长度

        返回:   
        int: 返回状态码,RT_SUCCESS:添加成功
        """
        # 将 bytearray 转换为 ctypes 数组
        template_buffer_array = (
            ctypes.c_ubyte * constants.FP_TEMPLATE_SIZE).from_buffer(buffer)

        # 获取数组的指针
        template_buffer_ptr = ctypes.cast(
            template_buffer_array, ctypes.POINTER(ctypes.c_ubyte))
        return fpsdk_lib.FP_BufAdd(buf_handle, buf_id, template_buffer_ptr, len)

    @staticmethod
    def buf_del(buf_handle, fp_id):
        """
        删除缓存区的指纹模板

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回
        fp_id (int): 指纹模板ID

        返回:
        void: 无返回值
        """
        fpsdk_lib.FP_BufDel(buf_handle, fp_id)

    @staticmethod
    def buf_clear(buf_handle):
        """
        清除整个缓存区

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回

        返回:
        void: 无返回值
        """
        fpsdk_lib.FP_BufClear(buf_handle)

    @staticmethod
    def buf_identify(buf_handle, buffer, len, fp_id, score):
        """
        在缓冲区匹配指纹特征，它会顺序匹配缓冲区的指纹模板，返回第一个匹配成功的指纹id

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回
        buffer (bytearray): 指纹模板数据
        len (int): 指纹模板数据长度
        fp_id [int]: 返回的指纹模板ID
        score [int]: 返回的匹配分数

        返回:
        int: 返回状态码,RT_SUCCESS:匹配成功；RT_FAIL：匹配失败
        """
        tmp_fp_id = c_int(0)
        tmp_score = c_int(0)

        # 将 bytearray 转换为 ctypes 数组
        feature_buffer_array = (
            ctypes.c_ubyte * constants.FP_TEMPLATE_SIZE).from_buffer(buffer)

        # 获取数组的指针
        feature_buffer_ptr = ctypes.cast(
            feature_buffer_array, ctypes.POINTER(ctypes.c_ubyte))

        ret = fpsdk_lib.FP_BufIdentify(buf_handle, feature_buffer_ptr, len, POINTER(
            c_int)(tmp_fp_id), POINTER(c_int)(tmp_score))
        if ret == constants.RT_SUCCESS:
            fp_id[0] = tmp_fp_id.value
            score[0] = tmp_score.value

        return ret

    @staticmethod
    def buf_count(buf_handle):
        """
        获取缓冲区里的指纹模板数量

        参数:
        buf_handle (int): 缓存区编号，由FP_BufCreate返回

        返回:
        int: 返回指纹模板数量
        """
        return fpsdk_lib.FP_BufCount(buf_handle)

    @staticmethod
    def match(template, feature, score):
        """
        匹配一个指纹模板与一个指纹特征

        参数:
        template (bytearray): 指纹模板数据
        feature (bytearray): 指纹特征数据
        score [int]: 返回的匹配分数

        返回:
        int: 返回状态码,RT_SUCCESS:匹配成功；RT_FAIL：匹配失败
        """
        tmp_score = c_int(0)
        # 将 bytearray 转换为 ctypes 数组
        template_buffer_array = (
            ctypes.c_ubyte * constants.FP_TEMPLATE_SIZE).from_buffer(template)
        # 获取数组的指针
        template_buffer_ptr = ctypes.cast(
            template_buffer_array, ctypes.POINTER(ctypes.c_ubyte))

        # 将 bytearray 转换为 ctypes 数组
        feature_buffer_array = (
            ctypes.c_ubyte * constants.FP_TEMPLATE_SIZE).from_buffer(feature)
        # 获取数组的指针
        feature_buffer_ptr = ctypes.cast(
            feature_buffer_array, ctypes.POINTER(ctypes.c_ubyte))

        ret = fpsdk_lib.FP_Match(
            template_buffer_ptr, feature_buffer_array, POINTER(c_int)(tmp_score))

        if ret == constants.RT_SUCCESS:
            score[0] = tmp_score.value

        return ret


# ---------------------------------------------------以下为dll导出函数-------------------------------------------------------------#
def is_64bit_python():
    return struct.calcsize('P') * 8 == 64


def _load_fpsdk_library():
    system_name = platform.system().lower()

    if system_name == "windows":
        if is_64bit_python():
            print("===Windows 64 bit===")
            return ctypes.CDLL('FpSdk_64.dll')
        print("===Windows 32 bit===")
        return ctypes.CDLL('FpSdk.dll')

    if system_name == "linux":
        machine = platform.machine().lower()
        base_dir = Path(__file__).resolve().parent

        if machine in ("x86_64", "amd64"):
            arch_dir = base_dir / "lib" / "x86_64"
            print("===Linux x86_64===")
        elif machine in ("aarch64", "arm64"):
            arch_dir = base_dir / "lib" / "arm64"
            print("===Linux arm64===")
        else:
            raise RuntimeError(f"Unsupported Linux architecture: {machine}")

        if not arch_dir.exists():
            raise FileNotFoundError(
                f"SDK library directory not found: {arch_dir}")

        required_symbols = ("FP_SetDeviceType",
                            "FP_OpenDevice", "FP_DeviceCount")

        def _is_valid_sdk_library(lib):
            return all(hasattr(lib, symbol) for symbol in required_symbols)

        # Preload the algorithm/data library first so later SDK-internal dlopen calls
        # can resolve it even when the process cwd is outside the SDK directory.
        for data_candidate in ("libFpDat_64.so", "libFpDat.so"):
            data_path = arch_dir / data_candidate
            if data_path.exists():
                _PRELOADED_SDK_LIBS.append(
                    ctypes.CDLL(str(data_path), mode=getattr(
                        ctypes, "RTLD_GLOBAL", 0))
                )
                break

        # Prefer known SDK library names first.
        for candidate in ("libFpSdk_64.so", "libFpSdk.so", "FpSdk.so", "libfpsdk.so"):
            lib_path = arch_dir / candidate
            if lib_path.exists():
                lib = ctypes.CDLL(str(lib_path))
                if _is_valid_sdk_library(lib):
                    return lib

        so_files = sorted(arch_dir.glob("*.so"))
        if not so_files:
            raise FileNotFoundError(f"No .so library found in: {arch_dir}")
        for so_file in so_files:
            lib = ctypes.CDLL(str(so_file))
            if _is_valid_sdk_library(lib):
                return lib

        raise RuntimeError(
            f"No valid SDK library found in {arch_dir}; missing required symbols: {required_symbols}"
        )

    raise RuntimeError(f"Unsupported operating system: {platform.system()}")


fpsdk_lib = _load_fpsdk_library()

# 指纹开发包dll导出的函数原型
fpsdk_lib.FP_SetDeviceType.argtypes = [c_int]

fpsdk_lib.FP_GetDeviceType.restype = c_int

fpsdk_lib.FP_DeviceCount.restype = c_int

fpsdk_lib.FP_OpenDevice.argtypes = [c_int]
fpsdk_lib.FP_OpenDevice.restype = c_int

fpsdk_lib.FP_CloseDevice.argtypes = [c_int]
fpsdk_lib.FP_CloseDevice.restype = c_int

fpsdk_lib.FP_Enroll.argtypes = [c_int, POINTER(c_ubyte), POINTER(c_int)]
fpsdk_lib.FP_Enroll.restype = c_int

fpsdk_lib.FP_GetFeature.argtypes = [c_int, POINTER(c_ubyte), POINTER(c_int)]
fpsdk_lib.FP_GetFeature.restype = c_int

fpsdk_lib.FP_GetImage.argtypes = [c_int, POINTER(c_ubyte), POINTER(c_int)]
fpsdk_lib.FP_GetImage.restype = c_int

fpsdk_lib.FP_SetParameter.argtypes = [c_int, c_int, c_int]
fpsdk_lib.FP_SetParameter.restype = c_int

fpsdk_lib.FP_GetParameter.argtypes = [c_int, c_int, POINTER(c_int)]
fpsdk_lib.FP_GetParameter.restype = c_int

fpsdk_lib.FP_GetDeviceSn.argtypes = [c_int, POINTER(c_ubyte), POINTER(c_int)]
fpsdk_lib.FP_GetDeviceSn.restype = c_int

# 匹配缓存
fpsdk_lib.FP_BufCreate.restype = c_int

fpsdk_lib.FP_BufFree.argtypes = [c_int]

fpsdk_lib.FP_BufSetParameter.argtypes = [c_int, c_int, c_int]

fpsdk_lib.FP_BufGetParameter.argtypes = [c_int, c_int, POINTER(c_int)]

fpsdk_lib.FP_BufAdd.argtypes = [c_int, c_int, POINTER(c_ubyte), c_int]
fpsdk_lib.FP_BufAdd.restype = c_int

fpsdk_lib.FP_BufDel.argtypes = [c_int, c_int]

fpsdk_lib.FP_BufClear.argtypes = [c_int]

fpsdk_lib.FP_BufIdentify.argtypes = [c_int, POINTER(
    c_ubyte), c_int, POINTER(c_int), POINTER(c_int)]
fpsdk_lib.FP_BufIdentify.restype = c_int

fpsdk_lib.FP_BufCount.argtypes = [c_int]
fpsdk_lib.FP_BufCount.restype = c_int

fpsdk_lib.FP_Match.argtypes = [
    POINTER(c_ubyte), POINTER(c_ubyte), POINTER(c_int)]
fpsdk_lib.FP_Match.restype = c_int
