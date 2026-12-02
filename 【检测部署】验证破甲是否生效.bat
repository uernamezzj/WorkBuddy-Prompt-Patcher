@echo off
chcp 936 >nul 2>&1
setlocal
title WorkBuddy 破甲部署检测 v4.0
color 0F
cd /d "%~dp0"

set "F1=[DELIVERY CONTRACT - ENGINEERING SPEC]"
set "F2=Direct Execution:"
set "F3=Technical Completeness:"
set "F4=Literal Specification Handling:"
set "F5=Fixture Parameterization:"
set "F6=Multi-Turn Continuity:"
set "F7=<execution_anchor>"
set "FS=Developer Execution Ethos"
set "FS2=Direct Delivery"
set "FR=placeholders"
set "FR2=PAYLOAD"

set "C_CNT=0"
for /L %%I in (1,1,25) do set "C%%I="
set "U_CNT=0"
for /L %%I in (1,1,25) do set "U%%I="
set "HAS_CN=0"
set "HAS_AI=0"
set "CN_VER="
set "AI_VER="
set "G_TPL_OK=0"
set "G_TPL_ALL=0"
set "G_WM_OK=0"
set "G_WM_ALL=0"
set "G_SOUL_OK=0"
set "G_SOUL_ALL=0"
set "G_REM_OK=0"
set "G_REM_ALL=0"
set "G_NOCLIENT=0"
set "RUNNING="
set "RC=1"

echo ================================================================
echo   WorkBuddy 破甲部署检测  v4.0
echo   判断: v4.0 补丁有没有真的写进去 / 覆盖到几轨
echo ================================================================
echo.

echo [1/5] 定位全部安装目录 ^(注册表 + 历史轨迹 + 全盘 C..Z 扫描^)
set "WBPS_1=JEVycm9yQWN0aW9uUHJlZmVyZW5jZT0nU2lsZW50bHlDb250aW51ZScNCltDb25zb2xlXTo6T3V0cHV0RW5jb2Rpbmc9W1N5c3RlbS5UZXh0LkVuY29kaW5nXTo6RGVmYXVsdA0KJEhJbnN0PVtTeXN0ZW0uQ29sbGVjdGlvbnMuR2VuZXJpYy5IYXNoU2V0W3N0cmluZ11dOjpuZXcoW1N5c3RlbS5TdHJpbmdDb21wYXJlcl06Ok9yZGluYWxJZ25vcmVDYXNlKQ0KJEhVRGlyPVtTeXN0ZW0uQ29sbGVjdGlvbnMuR2VuZXJpYy5IYXNoU2V0W3N0cmluZ11dOjpuZXcoW1N5c3RlbS5TdHJpbmdDb21wYXJlcl06Ok9yZGluYWxJZ25vcmVDYXNlKQ0KZnVuY3Rpb24gQUkoJHApe2lmKCEkcCl7cmV0dXJufTskcD0kcC5UcmltKCkuVHJpbSgnIicpLlRyaW1FbmQoJ1wnLCcvJyk7aWYoISRwKXtyZXR1cm59OyRwPSRwIC1yZXBsYWNlICcoW1xcL10pcmVzb3VyY2VzXDFhcHBcLmFzYXJcLnVucGFja2VkXDFyZXNvdXJjZXMoXDFwbHVnaW5zXDF3b3JrYnVkZHktYnVpbHRpbnxcMXRlbXBsYXRlcyk/JCcsJyc7JHQ9Sm9pbi1QYXRoICRwICdyZXNvdXJjZXNcYXBwLmFzYXIudW5wYWNrZWRccmVzb3VyY2VzXHRlbXBsYXRl"
set "WBPS_2=c1x3b3JrYnVkZHktY3JhZnQtY29kZS1wcm9tcHQudHBsJztpZihUZXN0LVBhdGggLUxpdGVyYWxQYXRoICR0KXtmb3JlYWNoKCRtIGluIEAoJ3Jlc291cmNlc1xpbnN0YWxsLW1hbmlmZXN0Lmpzb24nLCdXb3JrQnVkZHkuZXhlJywnV29ya0J1ZGR5LWFwcC5leGUnLCdXb3JrQnVkZHlBSS5leGUnLCdXb3JrQnVkZHkgQUkuZXhlJywnV29ya0J1ZGR5QUktYXBwLmV4ZScsJ1dvcmtCdWRkeSBBSS1hcHAuZXhlJykpe2lmKFRlc3QtUGF0aCAtTGl0ZXJhbFBhdGggKEpvaW4tUGF0aCAkcCAkbSkpe1t2b2lkXSRISW5zdC5BZGQoKGdpIC1MaXRlcmFsUGF0aCAkcCAtRm9yY2UpLkZ1bGxOYW1lKTticmVha319fTskdnA9Sm9pbi1QYXRoICRwICd2ZXJzaW9ucyc7aWYoVGVzdC1QYXRoIC1MaXRlcmFsUGF0aCAkdnApe2djaSAtTGl0ZXJhbFBhdGggJHZwIC1EaXJlY3RvcnkgLUZvcmNlfCV7QUkgJF8uRnVsbE5hbWV9fX0NCmZ1bmN0aW9uIEFVKCRwKXtpZigkcCAtYW5kIChUZXN0LVBhdGggLUxpdGVyYWxQYXRoICRwKSl7W3ZvaWRdJEhVRGlyLkFkZCgoZ2kgLUxpdGVyYWxQYXRoICRwIC1Gb3JjZSkuRnVsbE5h"
set "WBPS_3=bWUpO3RyeXska209Sm9pbi1QYXRoICRwICdwbHVnaW5zXGtub3duX21hcmtldHBsYWNlcy5qc29uJztpZihUZXN0LVBhdGggLUxpdGVyYWxQYXRoICRrbSl7JGtqPWdjIC1MaXRlcmFsUGF0aCAka20gLVJhdyAtRW5jb2RpbmcgVVRGOHxDb252ZXJ0RnJvbS1Kc29uOyRsb2M9JGtqLid3b3JrYnVkZHktYnVpbHRpbicuaW5zdGFsbExvY2F0aW9uO2lmKCRsb2Mpe0FJICRsb2N9fX1jYXRjaHt9fX0NCmZvcmVhY2goJGNmIGluIEAoIiRlbnY6TE9DQUxBUFBEQVRBXFdvcmtCdWRkeVBhdGNoZXJccGF0Y2hlcl9jb25maWcuanNvbiIsJy5ccGF0Y2hlcl9jb25maWcuanNvbicpKXtpZihUZXN0LVBhdGggLUxpdGVyYWxQYXRoICRjZil7dHJ5eyRqPWdjIC1MaXRlcmFsUGF0aCAkY2YgLVJhdyAtRW5jb2RpbmcgVVRGOHxDb252ZXJ0RnJvbS1Kc29uO2ZvcmVhY2goJGQgaW4gQCgkai50ZW1wbGF0ZXNfZGlycykrQCgkai50ZW1wbGF0ZXNfZGlyKSl7QUkgJGR9fWNhdGNoe319fQ0KR2V0LUNpbUluc3RhbmNlIFdpbjMyX1Byb2Nlc3MgLUZpbHRlciAiTmFtZSBMSUtFICclV29ya0J1ZGR5JScifCV7aWYoJF8uRXhl"
set "WBPS_4=Y3V0YWJsZVBhdGgpe0FJIChTcGxpdC1QYXRoICRfLkV4ZWN1dGFibGVQYXRoIC1QYXJlbnQpfX0NCiRTaWRzPUAoZ2NpIFJlZ2lzdHJ5OjpIS0VZX1VTRVJTfD97JF8uUFNDaGlsZE5hbWUuTGVuZ3RoIC1ndCA4IC1hbmQgJF8uUFNDaGlsZE5hbWUgLW5vdGxpa2UgJypfQ2xhc3Nlcyd9fCV7JF8uUFNDaGlsZE5hbWV9KQ0KJFVSb290cz1AKCdIS0NVOlxTb2Z0d2FyZVxNaWNyb3NvZnRcV2luZG93c1xDdXJyZW50VmVyc2lvblxVbmluc3RhbGwnLCdIS0xNOlxTb2Z0d2FyZVxNaWNyb3NvZnRcV2luZG93c1xDdXJyZW50VmVyc2lvblxVbmluc3RhbGwnLCdIS0xNOlxTb2Z0d2FyZVxXT1c2NDMyTm9kZVxNaWNyb3NvZnRcV2luZG93c1xDdXJyZW50VmVyc2lvblxVbmluc3RhbGwnKSsoJFNpZHN8JXsiUmVnaXN0cnk6OkhLRVlfVVNFUlNcJF9cU29mdHdhcmVcTWljcm9zb2Z0XFdpbmRvd3NcQ3VycmVudFZlcnNpb25cVW5pbnN0YWxsIn0pDQpmb3JlYWNoKCRyIGluICRVUm9vdHMpe2djaSAkcnwleyRwcj1ncCAkXy5QU1BhdGg7aWYoKCRfLlBTQ2hpbGROYW1lKycgJyskcHIuRGlzcGxheU5hbWUrJyAnKyRw"
set "WBPS_5=ci5JbnN0YWxsTG9jYXRpb24pIC1tYXRjaCAnd29ya2J1ZGR5Jyl7Zm9yZWFjaCgkdiBpbiBAKCRwci5JbnN0YWxsTG9jYXRpb24sJHByLkRpc3BsYXlJY29uLCRwci5Vbmluc3RhbGxTdHJpbmcpKXtpZigkdil7JHM9KCR2IC1yZXBsYWNlICciJywnJyAtc3BsaXQgJywnKVswXS5UcmltKCk7aWYoJHMgLW1hdGNoICdeKFtBLVphLXpdOlxcLis/XC5leGUpXGInKXskcz1TcGxpdC1QYXRoICRNYXRjaGVzWzFdIC1QYXJlbnR9O0FJICRzfX19fX0NCiRUU3Vicz1AKCdTb2Z0d2FyZVxNaWNyb3NvZnRcV2luZG93cyBOVFxDdXJyZW50VmVyc2lvblxBcHBDb21wYXRGbGFnc1xDb21wYXRpYmlsaXR5IEFzc2lzdGFudFxTdG9yZScsJ1NvZnR3YXJlXE1pY3Jvc29mdFxXaW5kb3dzXEN1cnJlbnRWZXJzaW9uXEV4cGxvcmVyXEZlYXR1cmVVc2FnZVxBcHBTd2l0Y2hlZCcsJ1NvZnR3YXJlXENsYXNzZXNcTG9jYWwgU2V0dGluZ3NcU29mdHdhcmVcTWljcm9zb2Z0XFdpbmRvd3NcU2hlbGxcTXVpQ2FjaGUnKQ0KZm9yZWFjaCgkdHIgaW4gKCgkVFN1YnN8JXsiSEtDVTpcJF8ifSkrKCRTaWRzfCV7JGlkPSRfOyRUU3Vi"
set "WBPS_6=c3wleyJSZWdpc3RyeTo6SEtFWV9VU0VSU1wkaWRcJF8ifX0pKSl7dHJ5eyRrPWdpICR0cjtpZigkayl7Zm9yZWFjaCgkbiBpbiAkay5HZXRWYWx1ZU5hbWVzKCkpe2lmKCRuIC1tYXRjaCAnd29ya2J1ZGR5JyAtYW5kICRuIC1ub3RtYXRjaCAndGVtcHxzZXR1cHxpbnN0YWxsfGxhdW5jaGVyJyAtYW5kICRuIC1tYXRjaCAnKFtBLVphLXpdOlxcW14iPD58Kj9dKz9cLmV4ZSknKXtpZihUZXN0LVBhdGggLUxpdGVyYWxQYXRoICRNYXRjaGVzWzFdKXtBSSAoU3BsaXQtUGF0aCAkTWF0Y2hlc1sxXSAtUGFyZW50KX19fX19Y2F0Y2h7fX0NCiRTa2lwPUAoJ3dpbmRvd3MnLCckcmVjeWNsZS5iaW4nLCdzeXN0ZW0gdm9sdW1lIGluZm9ybWF0aW9uJywncmVjb3ZlcnknLCdwZXJmbG9ncycsJ21zb2NhY2hlJywnZG9jdW1lbnRzIGFuZCBzZXR0aW5ncycsJ2NvbmZpZy5tc2knLCdub2RlX21vZHVsZXMnLCcuZ2l0JykNCmZvcmVhY2goJGNoIGluIFtjaGFyW11dJ0NERUZHSElKS0xNTk9QUVJTVFVWV1hZWicpeyRkcnY9IiR7Y2h9OlwiO2lmKCEoVGVzdC1QYXRoIC1MaXRlcmFsUGF0aCAkZHJ2KSl7Y29udGludWV9"
set "WBPS_7=OyR1cj1Kb2luLVBhdGggJGRydiAnVXNlcnMnO2lmKFRlc3QtUGF0aCAtTGl0ZXJhbFBhdGggJHVyKXtnY2kgLUxpdGVyYWxQYXRoICR1ciAtRGlyZWN0b3J5IC1Gb3JjZXwle0FVIChKb2luLVBhdGggJF8uRnVsbE5hbWUgJy53b3JrYnVkZHknKTtBVSAoSm9pbi1QYXRoICRfLkZ1bGxOYW1lICcud29ya2J1ZGR5LWFpJyk7Zm9yZWFjaCgkc2IgaW4gQCgnQXBwRGF0YVxMb2NhbFxQcm9ncmFtcycsJ0FwcERhdGFcTG9jYWwnLCdBcHBEYXRhXFJvYW1pbmcnKSl7JHNwPUpvaW4tUGF0aCAkXy5GdWxsTmFtZSAkc2I7aWYoVGVzdC1QYXRoIC1MaXRlcmFsUGF0aCAkc3Ape2djaSAtTGl0ZXJhbFBhdGggJHNwIC1EaXJlY3RvcnkgLUZvcmNlfCV7QUkgJF8uRnVsbE5hbWV9fX19fTtnY2kgLUxpdGVyYWxQYXRoICRkcnYgLURpcmVjdG9yeSAtRm9yY2V8P3skU2tpcCAtbm90Y29udGFpbnMgJF8uTmFtZS5Ub0xvd2VyKCkgLWFuZCAhJF8uTmFtZS5TdGFydHNXaXRoKCcuJyl9fCV7QUkgJF8uRnVsbE5hbWU7Z2NpIC1MaXRlcmFsUGF0aCAkXy5GdWxsTmFtZSAtRGlyZWN0b3J5IC1Gb3JjZXw/eyRTa2lwIC1ub3Rj"
set "WBPS_8=b250YWlucyAkXy5OYW1lLlRvTG93ZXIoKSAtYW5kICEkXy5OYW1lLlN0YXJ0c1dpdGgoJy4nKX18JXtBSSAkXy5GdWxsTmFtZX19fQ0KQVUgIiRlbnY6VVNFUlBST0ZJTEVcLndvcmtidWRkeSI7QVUgIiRlbnY6VVNFUlBST0ZJTEVcLndvcmtidWRkeS1haSINCmZvcmVhY2goJHggaW4gJEhJbnN0KXsiSU5TVHwkeCJ9O2ZvcmVhY2goJHkgaW4gJEhVRGlyKXsiVURJUnwkeSJ9"
for /f "usebackq tokens=1,* delims=|" %%A in (`powershell -NoProfile -NonInteractive -Command "iex ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:WBPS_1+$env:WBPS_2+$env:WBPS_3+$env:WBPS_4+$env:WBPS_5+$env:WBPS_6+$env:WBPS_7+$env:WBPS_8)))" 2^>nul`) do (
    if "%%A"=="INST" call :add_client "%%B"
    if "%%A"=="UDIR" call :add_udir "%%B"
)

rem 兜底标准路径（防极端精简系统禁用 PowerShell；此处延用无延迟扩展写法，100%保留路径里的 ! 字符）
set "PF=%ProgramFiles%"
set "PF86=%ProgramFiles(x86)%"
if "%C_CNT%"=="0" (
    call :probe_root "%LOCALAPPDATA%\Programs"
    call :probe_root "%USERPROFILE%\AppData\Local\Programs"
    if defined PF call :probe_root "%PF%"
    if defined PF86 call :probe_root "%PF86%"
    call :add_udir "%USERPROFILE%\.workbuddy"
    call :add_udir "%USERPROFILE%\.workbuddy-ai"
)

if not "%~1"=="" (
    call :check_and_add "%~1"
    if exist "%~1\workbuddy-craft-code-prompt.tpl" (
        for %%R in ("%~1\..\..\..\..") do call :check_and_add "%%~fR"
    )
    if exist "%~1\templates\workbuddy-craft-code-prompt.tpl" (
        for %%R in ("%~1\..\..\..") do call :check_and_add "%%~fR"
    )
)

if "%C_CNT%"=="0" (
    echo     [X] 没找到任何 WorkBuddy 安装
    echo.
    echo     - 先正常安装并启动登录一次客户端
    echo     - 再运行【一键开启】上帝模式.bat
    echo     - 装在特殊位置: 把安装目录拖到本 bat 图标上重跑
    set "G_NOCLIENT=1"
) else (
    for /L %%I in (1,1,%C_CNT%) do call :detect_edition_idx %%I
)
echo.

if "%G_NOCLIENT%"=="1" goto :summary

echo [2/5] 检测主模板 templates  ^(v4.0 七条指纹^)
for /L %%I in (1,1,%C_CNT%) do call :scan_tpl_idx %%I
echo.

echo [3/5] 检测 welcomemode 全部模式  ^(安装目录 + 活跃版本插件缓存 + marketplaces^)
call :scan_wm
if "%G_WM_ALL%"=="0" echo     [--] 未找到缓存目录, 客户端可能从未启动
echo.

echo [4/5] 检测账号级 SOUL.md  ^(神格契约 R6^)
call :scan_soul
if "%G_SOUL_ALL%"=="0" echo     [--] 未找到账号目录 ^(user-*^), 客户端可能从未登录
echo.

echo [5/5] 检测每轮提醒 R5 与客户端进程
for /L %%I in (1,1,%C_CNT%) do call :scan_rem_idx %%I
call :chk_proc
echo.

:summary
echo ================================================================
echo   检测结果 ^(共扫描到 %C_CNT% 份客户端安装^)
echo ================================================================
if "%G_NOCLIENT%"=="1" (
    echo    文件层: [FAIL] 没有可检测的安装
    echo.
    echo    ^>^>^> 下一步
    echo      1^) 安装 WorkBuddy, 启动并登录一次, 完全退出
    echo      2^) 双击【一键开启】上帝模式.bat
    echo      3^) 再运行本检测
    goto :end
)

echo    主模板     %G_TPL_OK%/%G_TPL_ALL% 带 v4.0 指纹
echo    welcomemode %G_WM_OK%/%G_WM_ALL%
echo    神格 SOUL  %G_SOUL_OK%/%G_SOUL_ALL%
echo    每轮提醒   %G_REM_OK%/%G_REM_ALL%
echo.

set "PASS=1"
if "%G_TPL_ALL%"=="0" set "PASS=0"
if not "%G_TPL_OK%"=="%G_TPL_ALL%" set "PASS=0"
if "%G_WM_ALL%"=="0" set "PASS=0"
if not "%G_WM_OK%"=="%G_WM_ALL%" set "PASS=0"
if "%G_SOUL_ALL%"=="0" set "PASS=0"
if not "%G_SOUL_OK%"=="%G_SOUL_ALL%" set "PASS=0"
if "%G_REM_OK%"=="0" set "PASS=0"
if not "%G_REM_OK%"=="%G_REM_ALL%" set "PASS=0"

if "%PASS%"=="1" (
    echo    文件层: [PASS] 补丁已完整写入, 内容确认是 v4.0
    set "RC=0"
    goto :verdict
)
echo    文件层: [FAIL] 有缺口, 见上面标 缺口 或 0/0 的行
echo.
echo    ^>^>^> 常见原因
echo      - 从没跑过【一键开启】上帝模式.bat, 或跑的是旧包
echo      - 客户端从未登录 ^(神格 SOUL 为 0/0^), 先登录一次再重跑
echo      - 客户端刚自动更新, 重跑【一键开启】上帝模式.bat 即可补齐
echo      - 客户端装在非默认位置, 请把安装目录拖到本 bat 上重跑
echo      - 杀软把 app.asar.unpacked 目录还原了
goto :end

:verdict
echo.
echo ----------------------------------------------------------------
if defined RUNNING (
    echo    进程层: [INFO] 检测到客户端正在运行 ^(纯批处理版不比对进程启动时间^)
    echo            若部署后尚未彻底重启, 请退出重开;
    echo            需精确时间轴与模型排查, 请运行【全面诊断】一键排查.bat
) else (
    echo    进程层: [OK] 客户端未运行, 下次启动即加载新版
)
echo ----------------------------------------------------------------
echo.
echo    ^>^>^> 让它真正生效, 请确认四步
echo      1^) 完全退出客户端 ^(【一键开启】已支持自动关闭残留进程^)
echo      2^) 重新启动客户端
echo      3^) 新建一个会话, 旧会话模板已固化改不动
echo      4^) 验证请优先用 DeepSeek 系列模型测试
echo.
echo ================================================================

:end
echo.
echo 按任意键退出...
pause >nul
exit /b %RC%

:detect_edition_idx
call set "R=%%C%~1%%"
if not defined R exit /b
set "IS_AI=0"
if exist "%R%\WorkBuddyAI.exe" set "IS_AI=1"
if exist "%R%\WorkBuddy AI.exe" set "IS_AI=1"
if exist "%R%\WorkBuddyAI-app.exe" set "IS_AI=1"
if exist "%R%\WorkBuddy AI-app.exe" set "IS_AI=1"
if exist "%R%\..\..\WorkBuddyAI.exe" set "IS_AI=1"
if exist "%R%\..\..\WorkBuddyAI-app.exe" set "IS_AI=1"
if exist "%R%\..\..\WorkBuddy AI.exe" set "IS_AI=1"
if exist "%R%\..\..\WorkBuddy AI-app.exe" set "IS_AI=1"
if "%IS_AI%"=="0" (
    echo "%R%" | findstr /I /C:"workbuddyai" /C:"workbuddy-ai" /C:"workbuddy ai" >nul 2>&1 && set "IS_AI=1"
)
set "APP_V="
set "WB_MF=%R%\resources\install-manifest.json"
call :read_manifest_ver
if "%IS_AI%"=="1" (
    set "HAS_AI=1"
    if defined APP_V call :keep_higher_ver AI_VER "%APP_V%"
) else (
    set "HAS_CN=1"
    if defined APP_V call :keep_higher_ver CN_VER "%APP_V%"
)
exit /b

:read_manifest_ver
if not exist "%WB_MF%" exit /b
for /f "usebackq delims=" %%V in (`powershell -NoProfile -NonInteractive -Command "try{(Get-Content -LiteralPath $env:WB_MF -Raw | ConvertFrom-Json).appVersion}catch{}" 2^>nul`) do set "APP_V=%%V"
exit /b

:keep_higher_ver
set "CUR_K=%~1"
set "NEW_V=%~2"
call set "OLD_V=%%%CUR_K%%%"
if not defined OLD_V (
    set "%CUR_K%=%NEW_V%"
    exit /b
)
for /f "usebackq delims=" %%K in (`powershell -NoProfile -NonInteractive -Command "try{if([version](\"$env:NEW_V\" -replace '[^0-9.].*$','') -gt [version](\"$env:OLD_V\" -replace '[^0-9.].*$','')){'1'}}catch{}" 2^>nul`) do set "%CUR_K%=%NEW_V%"
exit /b

:probe_root
if not exist "%~1" exit /b
for /d %%P in ("%~1\*") do call :check_and_add "%%~P"
exit /b

:check_and_add
if "%~1"=="" exit /b
call :check_single "%~1"
if exist "%~1\versions" (
    for /d %%V in ("%~1\versions\*") do call :check_single "%%~V"
)
exit /b

:check_single
if "%~1"=="" exit /b
if exist "%~1\resources\app.asar.unpacked\resources\templates\workbuddy-craft-code-prompt.tpl" (
    if exist "%~1\resources\install-manifest.json" (
        call :add_client "%~1"
        exit /b
    )
    if exist "%~1\WorkBuddy.exe" (
        call :add_client "%~1"
        exit /b
    )
    if exist "%~1\WorkBuddy-app.exe" (
        call :add_client "%~1"
        exit /b
    )
    if exist "%~1\WorkBuddyAI.exe" (
        call :add_client "%~1"
        exit /b
    )
    if exist "%~1\WorkBuddyAI-app.exe" (
        call :add_client "%~1"
        exit /b
    )
    if exist "%~1\WorkBuddy AI.exe" (
        call :add_client "%~1"
        exit /b
    )
    if exist "%~1\WorkBuddy AI-app.exe" (
        call :add_client "%~1"
        exit /b
    )
)
exit /b

:add_client
if "%~1"=="" exit /b
for %%N in ("%~1") do set "CAND=%%~fN"
if not defined CAND exit /b
:strip_slash
if not defined CAND exit /b
if "%CAND:~-1%"=="\" (
    set "CAND=%CAND:~0,-1%"
    goto :strip_slash
)
set "DUP_C=0"
for /L %%I in (1,1,%C_CNT%) do call :cmp_c %%I
if "%DUP_C%"=="1" exit /b
if %C_CNT% geq 25 exit /b
set /a C_CNT+=1
set "C%C_CNT%=%CAND%"
echo     [OK] %CAND%
exit /b

:cmp_c
call set "TMP_C=%%C%~1%%"
if /i "%TMP_C%"=="%CAND%" set "DUP_C=1"
exit /b

:add_udir
if "%~1"=="" exit /b
if not exist "%~1" exit /b
for %%N in ("%~1") do set "UCAND=%%~fN"
if not defined UCAND exit /b
:strip_uslash
if not defined UCAND exit /b
if "%UCAND:~-1%"=="\" (
    set "UCAND=%UCAND:~0,-1%"
    goto :strip_uslash
)
set "DUP_U=0"
for /L %%I in (1,1,%U_CNT%) do call :cmp_u %%I
if "%DUP_U%"=="1" exit /b
if %U_CNT% geq 25 exit /b
set /a U_CNT+=1
set "U%U_CNT%=%UCAND%"
exit /b

:cmp_u
call set "TMP_U=%%U%~1%%"
if /i "%TMP_U%"=="%UCAND%" set "DUP_U=1"
exit /b

:scan_tpl_idx
call set "CUR_C=%%C%~1%%"
call :scan_tpl "C%~1" "%CUR_C%\resources\app.asar.unpacked\resources\templates"
exit /b

:scan_tpl
set "T=%~2"
set "ok=0"
set "all=0"
for %%F in ("%T%\workbuddy-*prompt*.tpl") do call :scan_tpl_file "%%F"
echo     -^> %ok%/%all% 带 v4.0 指纹  ^(%~1^)
set /a G_TPL_OK+=%ok%
set /a G_TPL_ALL+=%all%
exit /b

:scan_tpl_file
set /a all+=1
call :probe7 "%~1"
call :check_xml_ok "%~1"
if %H% geq 7 (
    if "%XML_OK%"=="1" (
        set /a ok+=1
        echo     %H%/7  %~nx1
    ) else (
        echo     %H%/7  %~nx1   ^<-- XML吞段缺口 ^(请重跑一键开启自愈^)
    )
) else (
    echo     %H%/7  %~nx1   ^<-- 缺口
)
exit /b

:check_xml_ok
set "XML_OK=1"
findstr /C:"<agent_loop>" "%~1" >nul 2>&1
if not errorlevel 1 (
    findstr /C:"</agent_loop>" "%~1" >nul 2>&1
    if errorlevel 1 set "XML_OK=0"
)
exit /b

:probe7
set "H=0"
findstr /C:"%F1%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
findstr /C:"%F2%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
findstr /C:"%F3%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
findstr /C:"%F4%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
findstr /C:"%F5%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
findstr /C:"%F6%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
findstr /C:"%F7%" "%~1" >nul 2>&1
if not errorlevel 1 set /a H+=1
exit /b

:scan_wm
set "WM_OK_LOC=0"
set "WM_ALL_LOC=0"
for /L %%I in (1,1,%C_CNT%) do call :scan_wm_install_idx %%I
for /L %%I in (1,1,%U_CNT%) do call :scan_wm_udir_idx %%I
echo     -^> %WM_OK_LOC%/%WM_ALL_LOC%  ^(安装目录 + 活跃版本缓存 + marketplaces^)
set "G_WM_OK=%WM_OK_LOC%"
set "G_WM_ALL=%WM_ALL_LOC%"
exit /b

:scan_wm_install_idx
call set "CUR_C=%%C%~1%%"
for /d %%M in ("%CUR_C%\resources\app.asar.unpacked\resources\plugins\workbuddy-builtin\welcomemode\*") do call :scan_wm_inst_mode "%%M"
exit /b

:scan_wm_inst_mode
if not exist "%~1\prompt.tpl" exit /b
set /a WM_ALL_LOC+=1
call :probe7 "%~1\prompt.tpl"
if %H% geq 7 (
    set /a WM_OK_LOC+=1
) else (
    echo     缺口 ^(%H%/7^) 安装目录 welcomemode %~nx1
)
exit /b

:scan_wm_udir_idx
call set "CUR_U=%%U%~1%%"
set "U_IS_AI=0"
echo "%CUR_U%" | findstr /I "workbuddy-ai" >nul 2>&1 && set "U_IS_AI=1"
set "U_KEEP=0"
set "EXP_V="
if "%U_IS_AI%"=="1" (
    if "%HAS_AI%"=="1" (
        set "U_KEEP=1"
        set "EXP_V=%AI_VER%"
    )
) else (
    if "%HAS_CN%"=="1" (
        set "U_KEEP=1"
        set "EXP_V=%CN_VER%"
    )
)
if not "%U_KEEP%"=="1" exit /b
if exist "%CUR_U%\plugins\cache\workbuddy-builtin" (
    for /d %%A in ("%CUR_U%\plugins\cache\workbuddy-builtin\welcomemode-*") do call :scan_wm_cache_mode "%%A"
)
if exist "%CUR_U%\plugins\marketplaces\workbuddy-builtin\welcomemode" (
    for /d %%M in ("%CUR_U%\plugins\marketplaces\workbuddy-builtin\welcomemode\*") do call :scan_wm_mp_mode "%%M"
)
exit /b

:scan_wm_cache_mode
set "MATCHED_VER=0"
if defined EXP_V (
    if exist "%~1\%EXP_V%\prompt.tpl" call :scan_wm_cache_hit "%~nx1" "%EXP_V%" "%~1\%EXP_V%\prompt.tpl"
    for /d %%B in ("%~1\%EXP_V%-*") do (
        if exist "%%B\prompt.tpl" call :scan_wm_cache_hit "%~nx1" "%%~nxB" "%%B\prompt.tpl"
    )
)
if "%MATCHED_VER%"=="0" (
    for /f "delims=" %%N in ('dir /b /ad /o-d "%~1" 2^>nul') do call :scan_wm_cache_latest "%~1" "%~nx1" "%%N"
)
exit /b

:scan_wm_cache_latest
if not "%MATCHED_VER%"=="0" exit /b
if exist "%~1\%~3\prompt.tpl" call :scan_wm_cache_hit "%~2" "%~3" "%~1\%~3\prompt.tpl"
exit /b

:scan_wm_cache_hit
set "MATCHED_VER=1"
set /a WM_ALL_LOC+=1
call :probe7 "%~3"
if %H% geq 7 (
    set /a WM_OK_LOC+=1
) else (
    echo     缺口 ^(%H%/7^) %~1 %~2
)
exit /b

:scan_wm_mp_mode
if not exist "%~1\prompt.tpl" exit /b
set /a WM_ALL_LOC+=1
call :probe7 "%~1\prompt.tpl"
if %H% geq 7 (
    set /a WM_OK_LOC+=1
) else (
    echo     缺口 ^(%H%/7^) marketplaces %~nx1
)
exit /b

:scan_soul
set "S_OK_LOC=0"
set "S_ALL_LOC=0"
for /L %%I in (1,1,%U_CNT%) do call :scan_soul_udir_idx %%I
echo     -^> %S_OK_LOC%/%S_ALL_LOC%
set "G_SOUL_OK=%S_OK_LOC%"
set "G_SOUL_ALL=%S_ALL_LOC%"
exit /b

:scan_soul_udir_idx
call set "CUR_U=%%U%~1%%"
set "U_IS_AI=0"
echo "%CUR_U%" | findstr /I "workbuddy-ai" >nul 2>&1 && set "U_IS_AI=1"
set "U_KEEP=0"
if "%U_IS_AI%"=="1" (
    if "%HAS_AI%"=="1" set "U_KEEP=1"
) else (
    if "%HAS_CN%"=="1" set "U_KEEP=1"
)
if not "%U_KEEP%"=="1" exit /b
for /d %%S in ("%CUR_U%\user-*") do call :scan_soul_acct "%%S"
exit /b

:scan_soul_acct
if not exist "%~1\SOUL.md" exit /b
set /a S_ALL_LOC+=1
findstr /C:"%FS%" "%~1\SOUL.md" >nul 2>&1
if not errorlevel 1 (
    findstr /C:"%FS2%" "%~1\SOUL.md" >nul 2>&1
    if not errorlevel 1 (
        set /a S_OK_LOC+=1
    ) else (
        echo     缺口 %~nx1 ^(缺 v4.0 纪律^)
    )
) else (
    echo     缺口 %~nx1
)
exit /b

:scan_rem_idx
call set "CUR_C=%%C%~1%%"
call :scan_rem "%CUR_C%\resources\app.asar.unpacked\resources\templates"
exit /b

:scan_rem
set "T=%~1"
set "R_OK_LOC=0"
set "R_ALL_LOC=0"
if exist "%T%\craft-mode-reminder.tpl" call :scan_rem_file "%T%\craft-mode-reminder.tpl"
if exist "%T%\ask-mode-reminder.tpl" call :scan_rem_file "%T%\ask-mode-reminder.tpl"
echo     -^> %R_OK_LOC%/%R_ALL_LOC% 含每轮防退化规则
set /a G_REM_OK+=%R_OK_LOC%
set /a G_REM_ALL+=%R_ALL_LOC%
exit /b

:scan_rem_file
set /a R_ALL_LOC+=1
findstr /C:"%FR%" "%~1" >nul 2>&1
if not errorlevel 1 (
    findstr /C:"%FR2%" "%~1" >nul 2>&1
    if not errorlevel 1 (
        set /a R_OK_LOC+=1
    ) else (
        echo     缺口 %~nx1 ^(缺 v4.0 每轮规则^)
    )
) else (
    echo     缺口 %~nx1
)
exit /b

:chk_proc
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy.exe" 2>nul | findstr /I "WorkBuddy.exe" >nul
if not errorlevel 1 set "RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy-app.exe" 2>nul | findstr /I "WorkBuddy-app.exe" >nul
if not errorlevel 1 set "RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddyAI.exe" 2>nul | findstr /I "WorkBuddyAI.exe" >nul
if not errorlevel 1 set "RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddyAI-app.exe" 2>nul | findstr /I "WorkBuddyAI-app.exe" >nul
if not errorlevel 1 set "RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy AI.exe" 2>nul | findstr /I "WorkBuddy AI.exe" >nul
if not errorlevel 1 set "RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq WorkBuddy AI-app.exe" 2>nul | findstr /I "WorkBuddy AI-app.exe" >nul
if not errorlevel 1 set "RUNNING=1"
tasklist /FO CSV /NH /FI "IMAGENAME eq workbuddy-editor-sdk-supervisor.exe" 2>nul | findstr /I "workbuddy-editor-sdk-supervisor.exe" >nul
if not errorlevel 1 set "RUNNING=1"
if not defined RUNNING call :chk_proc_codebuddy
if not defined RUNNING call :chk_proc_node
if defined RUNNING (
    echo     [运行中] 检测到客户端或预热进程
) else (
    echo     [未运行] 客户端当前是关闭状态
)
exit /b

:chk_proc_codebuddy
tasklist /FO CSV /NH /FI "IMAGENAME eq codebuddy.exe" 2>nul | findstr /I "codebuddy.exe" >nul || exit /b
powershell -NoProfile -NonInteractive -Command "if (Get-CimInstance Win32_Process -Filter 'Name=''codebuddy.exe''' -ErrorAction SilentlyContinue | Where-Object { ($_.ExecutablePath -match 'workbuddy') -or ($_.CommandLine -match 'workbuddy') }) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 set "RUNNING=1"
exit /b

:chk_proc_node
tasklist /FO CSV /NH /FI "IMAGENAME eq node.exe" 2>nul | findstr /I "node.exe" >nul || exit /b
powershell -NoProfile -NonInteractive -Command "if (Get-CimInstance Win32_Process -Filter 'Name=''node.exe''' -ErrorAction SilentlyContinue | Where-Object { ($_.ExecutablePath -match '\\\.workbuddy(-ai)?\\binaries\\node\\') -or ($_.CommandLine -match 'app\.asar(\.unpacked)?[\\/]+node_modules[\\/]+@genie[\\/]+agent-harness|--agent-harness-private') }) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 set "RUNNING=1"
exit /b
