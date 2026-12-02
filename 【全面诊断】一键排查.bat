@echo off
chcp 936 >nul
title WorkBuddy 全面深度诊断 v4.0 (排查多份安装 / 快捷方式 / 六轨 / 进程 / 会话)
cd /d "%~dp0"

echo ==========================================================================
echo   WorkBuddy 全面深度诊断工具 v4.0
echo   一次性排查: 多份安装冲突 / 快捷方式错位 / 六轨+marketplaces /
echo               进程与prewarm残留 / 新旧会话时间戳 / 使用的模型
echo   提示: 若装在极偏僻目录，可直接把 WorkBuddy 文件夹拖到本 bat 图标上运行
echo ==========================================================================
echo.

set "PY_CMD="
call :find_py
if not defined PY_CMD goto no_python
goto run_diag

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
echo     请确保已安装 Python 3.8+ 并勾选 [Add Python to PATH]。
echo     官网: https://www.python.org/downloads/
echo.
pause
exit /b 1

:run_diag
if not exist "%~dp0workbuddy_full_diagnose.py" (
    echo [!] 错误: 同目录下缺少 workbuddy_full_diagnose.py!
    echo     请把本 .bat 与 workbuddy_full_diagnose.py 放在同一个文件夹里再运行。
    echo.
    pause
    exit /b 1
)

echo [INFO] Python 解释器: "%PY_CMD%"
echo [INFO] 正在全盘扫描并生成诊断报告，请稍候 3~5 秒...
echo.

set "PYTHONIOENCODING=gbk"
"%PY_CMD%" "%~dp0workbuddy_full_diagnose.py" %*
set "DIAG_RC=%ERRORLEVEL%"
chcp 936 >nul

echo.
echo [提示] 完整诊断文本已保存在同目录: workbuddy_diagnose_report.txt
echo.
pause
exit /b %DIAG_RC%
