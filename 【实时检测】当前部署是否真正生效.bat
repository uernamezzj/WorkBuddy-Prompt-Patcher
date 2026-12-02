@echo off
chcp 936 >nul
title WorkBuddy 实时生效检测 v4.0 (六轨 + 进程层 + 会话层)
cd /d "%~dp0"

echo ================================================================
echo    WorkBuddy 实时生效检测 v4.0 (六轨文件 + 进程加载 + 会话时间戳)
echo    说明: 专门测试当前部署的文件是否已写入并真正被客户端加载
echo ================================================================
echo.

set "PY_CMD="
call :find_py
if not defined PY_CMD goto no_python
goto run_verify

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
echo     请先安装 Python 3.10+ 并勾选 [Add Python to PATH]。
echo     或直接使用无需 Python 的基础检测: 【检测部署】验证破甲是否生效.bat
echo.
pause
exit /b 1

:run_verify
echo [INFO] 选用 Python 解释器: "%PY_CMD%"
echo [INFO] 正在执行六轨文件校验与进程/会话时间戳比对...
echo.

set "PYTHONIOENCODING=gbk"
"%PY_CMD%" "%~dp0batch_patch_prompts.py" --verify --verbose
set "PY_RC=%ERRORLEVEL%"
chcp 936 >nul

echo.
echo ================================================================
if not "%PY_RC%"=="0" goto :verify_fail
echo  [OK] 文件层六轨全绿!
echo       请重点确认上方 [A 进程层] 与 [B 会话层] 是否均为 [对勾/就绪]:
echo         - 若 A 层提示进程启动早于写入: 请彻底退出 WorkBuddy 后重开
echo         - 若 B 层提示会话早于写入: 请在客户端内新建一个会话
goto :verify_end

:verify_fail
echo  [!] 检测未完全通过 (退出码 = %PY_RC%)
echo      请对照上方矩阵中标记缺失的轨道:
echo        - 没跑过部署或客户端刚自动更新: 请重新运行【一键开启】上帝模式.bat
echo        - R4/R6 显示 0/0: 请先正常打开并登录一次 WorkBuddy 客户端

:verify_end
echo ================================================================
echo.
pause
exit /b %PY_RC%
