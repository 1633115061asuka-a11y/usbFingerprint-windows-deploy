
## all constant

class constants:
        
    ##
    ## 操作成功
    ##
    RT_SUCCESS							=0x00

    ##
    ## 操作失败
    ##
    RT_FAIL								=0x01

    ##
    ## 找不到设备，原因可能是：设备没有接入、驱动没有安装、设备类型设置不对
    ##
    RT_DEVICE_NOT_FOUND					=0x06

    ##
    ## 指纹质量低，
    ## 在登记指纹和实时获取指纹特征时，如因用户的手指脏或者按压位置不对导致采集到的指纹特征不合格。
    ## 此时，应该提示用户指纹质量低，并重新按压手指
    ##
    RT_BAD_QUALITY						=0x21

    ##
    ## 一般性错误
    ##
    RT_GENERALIZE						=0x30

    ##
    ## 指纹任务被取消，有其他线程或者进程在使用指纹仪。此时应该退出循环调用，让出指纹仪。
    ##
    RT_FP_CANCEL						=0x41


    ##
    ## 用于登记指纹，表示等待第一次按手指
    ##
    RT_NEED_FIRST_SWEEP					=0xFFF1
    ##
    ## 用于登记指纹，表示等待第二次按手指
    ##
    RT_NEED_SECOND_SWEEP				=0xFFF2
    ##
    ## 用于登记指纹，表示等待第三次按手指，也是最后一次。
    ##
    RT_NEED_THIRD_SWEEP					=0xFFF3
    ##
    ## 用于登记指纹，表示此时需要用户的手指离开传感器
    ##
    RT_NEED_RELEASE_FINGER				=0xFFF4

    ###parameter defines -------------------------------------------------------
    ##
    ## 获取指纹图像时，最大的位图大小，可用于申请内存空间
    ##
    MAX_BITMAP_BASE64_SIZE              =101438
    ##
    ## 指纹模板和指纹特征的大小
    ##
    FP_TEMPLATE_SIZE					=768

    ###for device type
    ##
    ## 设备类型，scsi通讯设备
    ##
    DEVICE_SCSI =0
    ##
    ## 设备类型，串口通讯设备
    ##
    DEVICE_SERIAL =1

    ##
    ## 用于设置缓存区识别指纹时的安全级别，用于FP_BufSetParameter 和 FP_BufGetParameter 的parameterId
    ## 它的合法值只有3、4、5，共3个值。默认是3。
    ##
    CNF_SECURITY_LEVEL_IDENTIFY = 1


    ##
    ## 用于设置指纹仪的安全级别，用于FP_SetParameter 和 FP_GetParameter 的parameterId
    ## 它的合法值只有3、4、5，共3个值。默认是3，值越高采集的指纹质量越高。
    ## 如果用户数比较多，推荐在登记指纹时设置为5。
    ##
    CNF_SECURITY_LEVEL_ENROLL = 2



