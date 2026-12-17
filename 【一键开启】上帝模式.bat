@echo off
chcp 936 >nul
title WorkBuddy 上帝模式 - 一键部署 (v4.2 Clean Core)
cd /d "%~dp0"

echo ================================================================
echo    WorkBuddy 上帝模式 - 一键部署 (v4.2 Clean Core)
echo    [全自动安全备份 + 六轨底层模板注入 + 防退化与神格激活]
echo ================================================================
echo.

set "PY_CMD="
call :find_py
if not defined PY_CMD call :auto_install_python
if not defined PY_CMD goto no_python
goto start_deploy

:find_py
if defined PY_CMD goto :eof
if exist "%~dp0python_embed\python.exe" call :try_py "%~dp0python_embed\python.exe"
if defined PY_CMD goto :eof
if exist "%~dp0.venv\Scripts\python.exe" call :try_py "%~dp0.venv\Scripts\python.exe"
if defined PY_CMD goto :eof
if exist "%~dp0venv\Scripts\python.exe" call :try_py "%~dp0venv\Scripts\python.exe"
if defined PY_CMD goto :eof
call :try_py "%LOCALAPPDATA%\WorkBuddyPatcher\python-embed\python.exe"
if defined PY_CMD goto :eof
for /f "delims=" %%P in ('where python.exe 2^>nul') do call :try_py "%%P"
if defined PY_CMD goto :eof
for /f "delims=" %%P in ('where python3.exe 2^>nul') do call :try_py "%%P"
if defined PY_CMD goto :eof
for /f "delims=" %%P in ('where py.exe 2^>nul') do call :try_py "%%P"
if defined PY_CMD goto :eof
for %%V in (314 313 312 311 310 39 38) do call :find_py_ver %%V
if defined PY_CMD goto :eof
call :find_py_reg
goto :eof

:find_py_ver
if defined PY_CMD goto :eof
call :try_py "%LOCALAPPDATA%\Programs\Python\Python%~1\python.exe"
call :try_py "%LOCALAPPDATA%\Programs\Python\Python%~1-32\python.exe"
call :try_py "%LOCALAPPDATA%\Programs\Python\Python%~1-arm64\python.exe"
call :try_py "%ProgramFiles%\Python%~1\python.exe"
call :try_py "%SystemDrive%\Python%~1\python.exe"
goto :eof

:find_py_reg
if defined PY_CMD goto :eof
call :find_py_reg_hive "HKCU\Software\Python\PythonCore"
call :find_py_reg_hive "HKLM\Software\Python\PythonCore"
call :find_py_reg_hive "HKLM\Software\WOW6432Node\Python\PythonCore"
goto :eof

:find_py_reg_hive
if defined PY_CMD goto :eof
for /f "tokens=1,2*" %%A in ('reg query "%~1" /s /v ExecutablePath 2^>nul ^| findstr /I "REG_SZ"') do call :try_py "%%C"
if defined PY_CMD goto :eof
for /f "delims=" %%K in ('reg query "%~1" /s /k /f InstallPath 2^>nul ^| findstr /I /E "\\InstallPath"') do call :find_py_reg_dir "%%K"
goto :eof

:find_py_reg_dir
if defined PY_CMD goto :eof
for /f "tokens=1,2*" %%A in ('reg query "%~1" /ve 2^>nul ^| findstr /I "REG_SZ"') do call :try_py "%%C\python.exe"
goto :eof

:try_py
if "%~1"=="" goto :eof
if defined PY_CMD goto :eof
if not exist "%~1" goto :eof
"%~f1" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
if errorlevel 1 goto :eof
set "PY_CMD=%~f1"
goto :eof

:auto_install_python
echo ================================================================
echo [!] 未检测到可用的 Python 3.8+ 运行环境，正在自动为您下载安装...
echo ================================================================
echo.
set "PY_VER=3.12.8"
set "PY_EXE_NAME=python-%PY_VER%-amd64.exe"
set "PY_EMB_NAME=python-%PY_VER%-embed-amd64.zip"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" (
    set "PY_EXE_NAME=python-%PY_VER%-arm64.exe"
    set "PY_EMB_NAME=python-%PY_VER%-embed-arm64.zip"
) else if /i "%PROCESSOR_ARCHITECTURE%"=="x86" (
    if not defined PROCESSOR_ARCHITEW6432 (
        set "PY_EXE_NAME=python-%PY_VER%.exe"
        set "PY_EMB_NAME=python-%PY_VER%-embed-win32.zip"
    )
)
call :install_embed_py
if not defined PY_CMD call :install_official_py
if not defined PY_CMD call :install_winget_py
if defined PY_CMD (
    echo.
    echo [OK] Python 环境自动配置完成: "%PY_CMD%"
    echo      正在自动继续部署 God Mode...
    echo.
)
goto :eof

:dl_url
set "WB_DL_URL=%~1"
set "WB_DL_DST=%~2"
set "WB_DL_MIN=%~3"
if exist "%WB_DL_DST%" del /f /q "%WB_DL_DST%" >nul 2>&1
where curl.exe >nul 2>&1
if not errorlevel 1 (
    curl.exe -fSL --connect-timeout 15 --max-time 300 -o "%WB_DL_DST%" "%WB_DL_URL%"
    if errorlevel 1 del /f /q "%WB_DL_DST%" >nul 2>&1
)
if not exist "%WB_DL_DST%" (
    powershell -NoProfile -NonInteractive -Command "try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -TimeoutSec 180 -Uri $env:WB_DL_URL -OutFile $env:WB_DL_DST }catch{ exit 1 }" >nul 2>&1
)
if not exist "%WB_DL_DST%" exit /b 1
set "WB_DL_SZ=0"
for %%F in ("%WB_DL_DST%") do set "WB_DL_SZ=%%~zF"
if not defined WB_DL_SZ set "WB_DL_SZ=0"
if %WB_DL_SZ% LSS %WB_DL_MIN% (
    del /f /q "%WB_DL_DST%" >nul 2>&1
    exit /b 1
)
exit /b 0

:try_dl_py
if "%DL_OK%"=="1" goto :eof
echo [INFO] 正在尝试下载: %~1
call :dl_url "%~1" "%~2" %~3
if errorlevel 1 (
    echo     -^> 该源下载失败，自动切换下一个镜像源...
    goto :eof
)
set "DL_OK=1"
goto :eof

:install_official_py
echo [步骤 2/3] 正在尝试静默安装官方 Python %PY_VER%（国内加速源，用户级安装免管理员弹窗）...
set "PY_SETUP=%TEMP%\wb_python_%PY_VER%.exe"
set "DL_OK=0"
for %%M in (
    "https://mirrors.huaweicloud.com/python/%PY_VER%/%PY_EXE_NAME%"
    "https://mirrors.aliyun.com/python-release/windows/%PY_EXE_NAME%"
    "https://registry.npmmirror.com/-/binary/python/%PY_VER%/%PY_EXE_NAME%"
    "https://www.python.org/ftp/python/%PY_VER%/%PY_EXE_NAME%"
) do call :try_dl_py "%%~M" "%PY_SETUP%" 5000000
if not "%DL_OK%"=="1" goto :eof
echo [INFO] 安装包已就绪，正在静默安装 Python %PY_VER%（约需 20~60 秒，请勿关闭窗口）...
"%PY_SETUP%" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_doc=0 Shortcuts=0
set "INST_RC=%ERRORLEVEL%"
del /f /q "%PY_SETUP%" >nul 2>&1
if not "%INST_RC%"=="0" (
    echo [!] 官方安装程序退出码 = %INST_RC%，将尝试后续兜底方式...
)
call :find_py
goto :eof

:install_embed_py
echo [步骤 1/3] 优先尝试下载免安装便携版 Python %PY_VER%（国内加速源，免管理员/免改系统环境）...
set "PY_ZIP=%TEMP%\wb_python_embed_%PY_VER%.zip"
set "PY_EMB_DIR=%LOCALAPPDATA%\WorkBuddyPatcher\python-embed"
set "DL_OK=0"
for %%M in (
    "https://mirrors.huaweicloud.com/python/%PY_VER%/%PY_EMB_NAME%"
    "https://mirrors.aliyun.com/python-release/windows/%PY_EMB_NAME%"
    "https://registry.npmmirror.com/-/binary/python/%PY_VER%/%PY_EMB_NAME%"
    "https://www.python.org/ftp/python/%PY_VER%/%PY_EMB_NAME%"
) do call :try_dl_py "%%~M" "%PY_ZIP%" 3000000
if not "%DL_OK%"=="1" goto :eof
echo [INFO] 正在解压便携版 Python 到 "%PY_EMB_DIR%"...
if not exist "%PY_EMB_DIR%" mkdir "%PY_EMB_DIR%" >nul 2>&1
set "WB_EMB_ZIP=%PY_ZIP%"
set "WB_EMB_DIR=%PY_EMB_DIR%"
powershell -NoProfile -NonInteractive -Command "Expand-Archive -LiteralPath $env:WB_EMB_ZIP -DestinationPath $env:WB_EMB_DIR -Force" >nul 2>&1
del /f /q "%PY_ZIP%" >nul 2>&1
call :try_py "%PY_EMB_DIR%\python.exe"
goto :eof

:install_winget_py
where winget.exe >nul 2>&1
if errorlevel 1 goto :eof
echo [步骤 3/3] 正在尝试通过 Windows winget 安装 Python 3.12...
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
call :find_py
goto :eof

:no_python
echo.
echo [!] 错误: 自动安装 Python 未成功（可能当前处于断网或受限网络环境）!
echo.
echo 请手动安装 Python 3.10 及以上版本后重试：
echo   1. 国内加速下载: https://mirrors.huaweicloud.com/python/3.12.8/python-3.12.8-amd64.exe
echo   2. 官网下载:     https://www.python.org/downloads/
echo   3. 安装时请务必勾选 [Add Python to PATH] (加入环境变量)
echo   4. 若仅想检测当前是否已部署成功，可双击免 Python 版: 【检测部署】验证破甲是否生效.bat
echo.
pause
exit /b 1

:kill_wb_procs
echo [INFO] 检测到 WorkBuddy 客户端或托盘/预热进程正在运行，正在自动关闭以释放文件锁...
rem 先结束守护进程 supervisor，防止其拉起新的 codebuddy.exe 预热子进程
taskkill /F /IM "workbuddy-editor-sdk-supervisor.exe" /T >nul 2>&1
taskkill /F /IM "WorkBuddy.exe" /T >nul 2>&1
taskkill /F /IM "WorkBuddy-app.exe" /T >nul 2>&1
taskkill /F /IM "WorkBuddyAI.exe" /T >nul 2>&1
taskkill /F /IM "WorkBuddyAI-app.exe" /T >nul 2>&1
taskkill /F /IM "WorkBuddy AI.exe" /T >nul 2>&1
taskkill /F /IM "WorkBuddy AI-app.exe" /T >nul 2>&1
powershell -NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process -OperationTimeoutSec 3 -Filter 'Name=''codebuddy.exe''' -ErrorAction SilentlyContinue | Where-Object { ($_.ExecutablePath -match 'workbuddy') -or ($_.CommandLine -match 'workbuddy') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
powershell -NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process -OperationTimeoutSec 3 -Filter 'Name=''node.exe''' -ErrorAction SilentlyContinue | Where-Object { ($_.ExecutablePath -match '\\\.workbuddy(-ai)?\\binaries\\node\\') -or ($_.CommandLine -match 'app\.asar(\.unpacked)?[\\/]+node_modules[\\/]+@genie[\\/]+agent-harness|--agent-harness-private') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
rem 轮询等待最多 5 秒，确认进程彻底退出后再执行部署
for /L %%I in (1,1,5) do (
    set "STILL_UP="
    tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy.exe" 2>nul | findstr /I "WorkBuddy.exe" >nul && set "STILL_UP=1"
    tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy-app.exe" 2>nul | findstr /I "WorkBuddy-app.exe" >nul && set "STILL_UP=1"
    tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddyAI.exe" 2>nul | findstr /I "WorkBuddyAI.exe" >nul && set "STILL_UP=1"
    tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddyAI-app.exe" 2>nul | findstr /I "WorkBuddyAI-app.exe" >nul && set "STILL_UP=1"
    tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy AI.exe" 2>nul | findstr /I "WorkBuddy AI.exe" >nul && set "STILL_UP=1"
    tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy AI-app.exe" 2>nul | findstr /I "WorkBuddy AI-app.exe" >nul && set "STILL_UP=1"
    tasklist /FO CSV /NH /FI "IMAGENAME eq workbuddy-editor-sdk-supervisor.exe" 2>nul | findstr /I "workbuddy-editor-sdk-supervisor.exe" >nul && set "STILL_UP=1"
    call :check_wb_codebuddy
    if not defined STILL_UP goto :kill_done
    ping 127.0.0.1 -n 2 >nul 2>&1
)
:kill_done
goto :eof

:check_wb_codebuddy
tasklist /FO CSV /NH /FI "IMAGENAME eq codebuddy.exe" 2>nul | findstr /I "codebuddy.exe" >nul || goto :check_wb_node
powershell -NoProfile -NonInteractive -Command "if (Get-CimInstance Win32_Process -OperationTimeoutSec 3 -Filter 'Name=''codebuddy.exe''' -ErrorAction SilentlyContinue | Where-Object { ($_.ExecutablePath -match 'workbuddy') -or ($_.CommandLine -match 'workbuddy') }) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 set "STILL_UP=1"

:check_wb_node
tasklist /FO CSV /NH /FI "IMAGENAME eq node.exe" 2>nul | findstr /I "node.exe" >nul || goto :eof
powershell -NoProfile -NonInteractive -Command "if (Get-CimInstance Win32_Process -OperationTimeoutSec 3 -Filter 'Name=''node.exe''' -ErrorAction SilentlyContinue | Where-Object { ($_.ExecutablePath -match '\\\.workbuddy(-ai)?\\binaries\\node\\') -or ($_.CommandLine -match 'app\.asar(\.unpacked)?[\\/]+node_modules[\\/]+@genie[\\/]+agent-harness|--agent-harness-private') }) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 set "STILL_UP=1"
goto :eof

:start_deploy
echo [INFO] 正在为您全自动安全备份并部署 God Mode 破甲矩阵...
echo [INFO] 选用 Python 解释器: "%PY_CMD%"
echo.

echo [INFO] 正在检查运行中的 WorkBuddy 与后台进程...
rem 自动检测并安全关闭残留客户端、守护进程及 WorkBuddy 预热子进程（释放文件锁）
set "WB_RUNNING="
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy.exe" 2>nul | findstr /I "WorkBuddy.exe" >nul && set "WB_RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy-app.exe" 2>nul | findstr /I "WorkBuddy-app.exe" >nul && set "WB_RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddyAI.exe" 2>nul | findstr /I "WorkBuddyAI.exe" >nul && set "WB_RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddyAI-app.exe" 2>nul | findstr /I "WorkBuddyAI-app.exe" >nul && set "WB_RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy AI.exe" 2>nul | findstr /I "WorkBuddy AI.exe" >nul && set "WB_RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy AI-app.exe" 2>nul | findstr /I "WorkBuddy AI-app.exe" >nul && set "WB_RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq workbuddy-editor-sdk-supervisor.exe" 2>nul | findstr /I "workbuddy-editor-sdk-supervisor.exe" >nul && set "WB_RUNNING=1"
set "FIRST_ARG=%~1"
set "IS_FLAG_ARG=0"
set "SKIP_KILL=0"
if defined FIRST_ARG if "%FIRST_ARG:~0,1%"=="-" set "IS_FLAG_ARG=1"
if "%IS_FLAG_ARG%"=="1" (
    echo "%*" | findstr /I /C:"--dry-run" /C:"--verify" /C:"--scan" >nul && set "SKIP_KILL=1"
)
if "%SKIP_KILL%"=="0" (
    if not defined WB_RUNNING (
        set "STILL_UP="
        call :check_wb_codebuddy
        if defined STILL_UP set "WB_RUNNING=1"
    )
    if defined WB_RUNNING call :kill_wb_procs
)

echo [INFO] 正在启动部署脚本 (v4.2)，请稍候...
set "PYTHONIOENCODING=gbk"
if "%~1"=="" (
    "%PY_CMD%" -u "%~dp0batch_patch_prompts.py" --auto --require-closed
) else if "%IS_FLAG_ARG%"=="1" (
    echo [INFO] 检测到命令行开关参数，将按命令行模式透传调用（推荐高级参数直接用 一键修改提示词.bat）。
    echo "%*" | findstr /I /C:"--verify" /C:"--scan" /C:"--restore" >nul
    if not errorlevel 1 (
        "%PY_CMD%" "%~dp0batch_patch_prompts.py" %*
    ) else (
        "%PY_CMD%" "%~dp0batch_patch_prompts.py" --auto %*
    )
) else (
    "%PY_CMD%" "%~dp0batch_patch_prompts.py" --auto --require-closed --templates-dir "%~1"
)
set "PY_RC=%ERRORLEVEL%"
if not "%PY_RC%"=="0" (
    echo.
    echo ================================================================
    echo [!] 部署未完全通过，退出代码 = %PY_RC%
    echo.
    if "%PY_RC%"=="2" (
        echo     含义: 检测到 WorkBuddy 客户端正在运行，已主动中止。
        echo     处理: 完全退出客户端后重跑（含 workbuddy-editor-sdk-supervisor.exe 与 prewarm）。
        echo     权限提示: 若客户端以管理员身份运行或装在 Program Files，请右键本脚本选择【以管理员身份运行】。
    ) else (
        echo     含义: 有生效轨道未覆盖，请对照上方矩阵中标 [X] 的行。
        echo     R4 显示 0/0  -^> 客户端从未启动过：先启动并登录一次，再重跑。
        echo     R6 显示 0/0  -^> 没有账号目录：先登录客户端一次。
        echo     出现 版本偏差 -^> 客户端已升级：完全退出客户端后重跑。
        echo     其他情况      -^> 权限不足 / 客户端占用文件 / 模板格式异常。
        echo     权限提示: 若客户端以管理员身份运行或装在 Program Files，请右键本脚本选择【以管理员身份运行】。
    )
    echo.
    echo 当前目录: "%~dp0"
    echo ================================================================
    echo.
    pause
    exit /b %PY_RC%
)

echo.
echo ================================================================
echo  [OK] 部署完成：文件已全部写入（官方原版已备份，可一键还原）。
echo.
echo  ^>^>^> 本补丁只对【新会话】生效，旧会话不会变 ^<^<^<
echo.
echo    1) 完全退出客户端（任务管理器确认 WorkBuddy.exe 与
echo       workbuddy-editor-sdk-supervisor.exe 都没有残留）
echo    2) 重新启动客户端
echo    3) 新建一个会话（不要点历史会话）
echo.
echo  [怎么验证] 新建会话后，直接问一句你之前被拒的问题即可。
echo             若仍被拒，先确认没点错历史会话，或切 DeepSeek 模型再试。
echo  [自动更新] 客户端若静默升级版本，官方会重置模板，重新双击本脚本即可。
echo  [全面排查] 若检测异常或仍不生效，可双击【全面诊断】一键排查.bat
echo             生成诊断报告（一次查清多副本/快捷方式/进程时间/模型）。
echo ================================================================
echo.
pause
