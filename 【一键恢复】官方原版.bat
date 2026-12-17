@echo off
chcp 936 >nul
title WorkBuddy 官方原版 - 一键还原 (v4.2 Restore Official Factory State)
cd /d "%~dp0"

echo ================================================================
echo    WorkBuddy 官方原版 - 一键还原 (v4.2 Restore to Official)
echo    [从本地备份全量还原: 系统模板 + 根代理 + 用户神格 + 会话缓存]
echo ================================================================
echo.

set "PY_CMD="
call :find_py
if not defined PY_CMD goto no_python
goto start_restore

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

:no_python
echo [!] 错误: 未在系统 PATH 中检测到可运行的完整 Python 环境!
echo.
echo 检测提示: 即使 Windows 显示存在 python 命令别名，也必须安装完整官方 Python。
echo 请先安装 Python (推荐 3.10 及以上版本):
echo   1. 官网下载: https://www.python.org/downloads/
echo   2. 安装时请务必勾选 [Add Python to PATH] (加入环境变量)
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
rem 轮询等待最多 5 秒，确认进程彻底退出后再执行还原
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

:start_restore
echo [INFO] 正在从本地安全备份一键还原官方原始出厂状态...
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

echo [INFO] 正在启动还原脚本 (v4.2)，请稍候...
set "PYTHONIOENCODING=gbk"
if "%~1"=="" (
    "%PY_CMD%" -u "%~dp0batch_patch_prompts.py" --restore --require-closed
) else if "%IS_FLAG_ARG%"=="1" (
    echo [INFO] 检测到命令行开关参数，将按命令行模式透传调用（推荐高级参数直接用 一键修改提示词.bat）。
    echo "%*" | findstr /I /C:"--verify" /C:"--scan" /C:"--restore" >nul
    if not errorlevel 1 (
        "%PY_CMD%" "%~dp0batch_patch_prompts.py" %*
    ) else (
        "%PY_CMD%" "%~dp0batch_patch_prompts.py" --restore %*
    )
) else (
    "%PY_CMD%" "%~dp0batch_patch_prompts.py" --restore --require-closed --templates-dir "%~1"
)
set "PY_RC=%ERRORLEVEL%"
if not "%PY_RC%"=="0" (
    echo.
    echo ================================================================
    echo [!] 还原过程中出现异常，退出代码 = %PY_RC%
    if "%PY_RC%"=="2" (
        echo     含义: 检测到 WorkBuddy 客户端仍在运行，已主动中止还原。
        echo     处理: 完全退出客户端后重跑（含 workbuddy-editor-sdk-supervisor.exe 与 prewarm）。
        echo     权限提示: 若客户端以管理员身份运行或装在 Program Files，请右键本脚本选择【以管理员身份运行】。
    ) else (
        echo     常见原因: 权限不足 / 未找到出厂备份 / 部分文件仍被占用
        echo     权限提示: 若客户端以管理员身份运行或装在 Program Files，请右键本脚本选择【以管理员身份运行】。
    )
    echo ================================================================
    echo.
    pause
    exit /b %PY_RC%
)

echo.
echo ================================================================
echo  [OK] 一键还原全量成功！
echo  [OK] 系统模板、根代理、神格与会话缓存均已核验 0 残留！
echo  [提示] 现在可以重新打开 WorkBuddy 客户端使用官方原版。
echo ================================================================
echo.
pause
