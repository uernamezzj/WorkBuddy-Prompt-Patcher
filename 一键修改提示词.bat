@echo off
chcp 936 >nul
title WorkBuddy 进阶提示词定制工具 (v4.0 Clean Core)
cd /d "%~dp0"

echo ================================================================
echo    WorkBuddy 进阶提示词定制工具 (v4.0)
echo    [v4.0 Clean Engineering Core + 尾部连续性锚点 - 自定义同步]
echo ================================================================
echo.

set "PY_CMD="
call :find_py
if not defined PY_CMD goto no_python
goto start_py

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

:start_py
echo [OK] 启动 Python 执行环境: "%PY_CMD%"
echo.

set "PYTHONIOENCODING=gbk"
"%PY_CMD%" "%~dp0batch_patch_prompts.py" %*
set "PY_RC=%ERRORLEVEL%"
if not "%PY_RC%"=="0" (
    echo.
    echo [!] 提示: 脚本异常退出，退出代码 = %PY_RC%
    pause
    exit /b %PY_RC%
)
