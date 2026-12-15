@echo off
chcp 936 >nul
setlocal enabledelayedexpansion

echo ==============================
echo 开始 usbFingerprint Windows 部署流程
echo ==============================
echo.

set SOURCE_DIR=%~dp0
set DEPLOY_DIR=%SOURCE_DIR%..\usbFingerprint-deploy

echo 源目录: %SOURCE_DIR%
echo 部署目录: %DEPLOY_DIR%
echo.

if not exist "%SOURCE_DIR%" (
    echo [错误] 源目录不存在！
    pause
    exit /b 1
) else (
    echo [成功] 源目录存在
)
echo.

echo [1/8] 创建部署目录
if not exist "%DEPLOY_DIR%" (
    mkdir "%DEPLOY_DIR%" 2>nul
    if exist "%DEPLOY_DIR%" (
        echo [成功] 部署目录创建成功
    ) else (
        echo [错误] 无法创建部署目录
        pause
        exit /b 1
    )
) else (
    echo [信息] 部署目录已存在
)
echo.

echo [2/8] 清理 __pycache__
if exist "%SOURCE_DIR%\__pycache__" (
    rmdir /s /q "%SOURCE_DIR%\__pycache__" 2>nul
    echo [成功] 已清理 __pycache__
)
echo.

echo [3/8] 编译 .pyc 文件
cd /d "%SOURCE_DIR%"
python -m compileall .
echo 编译完成
echo.

echo [4/8] 清空部署目录
if exist "%DEPLOY_DIR%" (
    del /s /q "%DEPLOY_DIR%\*" 2>nul
    for /d %%i in ("%DEPLOY_DIR%\*") do rmdir /s /q "%%i" 2>nul
    echo [成功] 已清空
)
echo.

echo [5/8] 拷贝 .pyc 文件
set PYCACHE_DIR=%SOURCE_DIR%\__pycache__
if not exist "%PYCACHE_DIR%" (
    echo [错误] __pycache__ 目录不存在
    pause
    exit /b 1
)

cd /d "%PYCACHE_DIR%"

REM 添加 language_manager 到文件列表
set FILES=config_manager database device gui logger mainFP platform_utils task_manager text_queue timer_manager language_manager
set COPY_COUNT=0

for %%f in (%FILES%) do (
    for %%p in (%%f.cpython-*.pyc) do (
        if exist "%%p" (
            copy "%%p" "%DEPLOY_DIR%\%%f.pyc" >nul 2>&1
            set /a COPY_COUNT+=1
            echo 已拷贝 %%f.pyc
        ) else (
            echo [警告] 未找到 %%f.pyc
        )
    )
)
echo 已拷贝 !COPY_COUNT! 个 .pyc 文件
cd /d "%SOURCE_DIR%"
echo.

echo [6/8] 拷贝配置文件和可执行文件
set EXE_COUNT=0

REM 拷贝 fingerprint.json
if exist "%SOURCE_DIR%\fingerprint.json" (
    copy "%SOURCE_DIR%\fingerprint.json" "%DEPLOY_DIR%\" >nul 2>&1
    echo 已拷贝 fingerprint.json
)

REM 拷贝 fingerprint_backup.json
if exist "%SOURCE_DIR%\fingerprint_backup.json" (
    copy "%SOURCE_DIR%\fingerprint_backup.json" "%DEPLOY_DIR%\" >nul 2>&1
    echo 已拷贝 fingerprint_backup.json
)

REM 拷贝语言文件目录
echo 正在拷贝语言文件...
if exist "%SOURCE_DIR%\locales" (
    xcopy "%SOURCE_DIR%\locales" "%DEPLOY_DIR%\locales\" /E /I /Y >nul 2>&1
    echo 已拷贝 locales 文件夹
    dir "%SOURCE_DIR%\locales" 2>nul
) else (
    echo [警告] locales 目录不存在，请确保语言文件已创建
)

REM 拷贝 Natrotech*.exe 文件
echo 正在拷贝 Natrotech*.exe 文件...
for %%f in ("%SOURCE_DIR%\Natrotech*.exe") do (
    if exist "%%f" (
        copy "%%f" "%DEPLOY_DIR%\" >nul 2>&1
        echo 已拷贝 %%~nxf
        set /a EXE_COUNT+=1
    )
)

if !EXE_COUNT! equ 0 (
    echo 警告: 未找到 Natrotech*.exe 文件
) else (
    echo 已拷贝 !EXE_COUNT! 个可执行文件
)
echo.

echo [7/8] 复制文件夹
if exist "%SOURCE_DIR%\fpsdk" (
    xcopy "%SOURCE_DIR%\fpsdk" "%DEPLOY_DIR%\fpsdk\" /E /I /Y >nul 2>&1
    echo 已复制 fpsdk 文件夹
)
if exist "%SOURCE_DIR%\fp" (
    xcopy "%SOURCE_DIR%\fp" "%DEPLOY_DIR%\fp\" /E /I /Y >nul 2>&1
    echo 已复制 fp 文件夹
)


echo [8/8] 创建启动脚本
REM 创建启动脚本，设置编码和语言环境
(
echo @echo off
echo chcp 65001 >nul
echo set PYTHONIOENCODING=utf-8
echo echo ==============================
echo echo 指纹门禁系统
echo echo ==============================
echo echo.
echo python mainFP.pyc
echo pause
) > "%DEPLOY_DIR%\start.bat"
echo 已创建启动脚本 start.bat

echo.
echo ==============================
echo 部署完成！
echo ==============================
echo.
echo 部署目录内容:
dir "%DEPLOY_DIR%"
echo.
echo 运行: cd /d "%DEPLOY_DIR%" ^&^& python mainFP.pyc
echo 或双击 start.bat 启动程序
echo.
echo 已包含多语言支持:
echo   - locales\zh.json (简体中文)
echo   - locales\en.json (English)
echo   - locales\vi.json (Tiếng Việt)
echo.
pause