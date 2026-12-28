@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
title Rest Electric - 局域网用电看板
pushd "%~dp0web" || goto :missing
set "PORT=5188"

where.exe node.exe >nul 2>&1 || goto :node
where.exe npm.cmd >nul 2>&1 || goto :node

rem Pick a private IPv4 address, preferring Wi-Fi over Ethernet and skipping virtual adapters.
set "LAN_IP="
set "NET_JS=const nets=require('node:os').networkInterfaces();"
set "NET_JS=%NET_JS% const virtual=/virtual|vethernet|vmware|wsl|vpn|tailscale|zerotier|tun|tap|loopback|meta|bluetooth|虚拟|蓝牙/i;"
set "NET_JS=%NET_JS% const wifi=n=>Number(/wi-?fi|wlan|无线/i.test(n));"
set "NET_JS=%NET_JS% const names=Object.keys(nets).filter(n=>!virtual.test(n)).sort((a,b)=>wifi(b)-wifi(a));"
set "NET_JS=%NET_JS% const local=/^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)/;"
set "NET_JS=%NET_JS% const ip=names.flatMap(n=>nets[n]).find(i=>i.family==='IPv4'&&!i.internal&&local.test(i.address));"
for /f "delims=" %%I in ('node.exe -e "%NET_JS% if(ip) console.log(ip.address)"') do set "LAN_IP=%%I"
set "NET_JS="
if not defined LAN_IP set "LAN_IP=127.0.0.1"
set "URL=http://%LAN_IP%:%PORT%/"
echo.
echo  电脑访问  %URL%
if "%LAN_IP%"=="127.0.0.1" (
    echo  未检测到可用的局域网地址，仅限本机访问。连接 Wi-Fi 后请重新启动。
) else (
    echo  手机访问  %URL%
    echo  手机预览  %URL%?preview  [只读测试数据]
    echo  请让手机和电脑连接同一可信局域网。
)
echo.

rem Only reuse a running Rest Electric Vite server.
node -e "fetch(process.env.URL,{signal:AbortSignal.timeout(1500),redirect:'error'}).then(r=>r.text()).then(s=>process.exit(s.includes('<title>Rest Electric')&&s.includes('/@vite/client')?0:1)).catch(()=>process.exit(1))"
if not errorlevel 1 (
    echo 看板已在运行，正在打开 %URL%
    start "" "%URL%"
    popd
    echo 按任意键关闭本提示窗口，原服务继续运行。
    pause >nul
    exit /b 0
)

if not exist "node_modules\.bin\vite.cmd" (
    echo 首次启动，正在安装前端依赖，请稍候...
    call npm.cmd ci --no-audit --no-fund
    if errorlevel 1 goto :failed
)

echo 正在启动用电看板，浏览器将自动打开 %URL%
echo 请保留此窗口。按 Ctrl+C 或关闭窗口即可停止服务。
echo.
call npm.cmd run dev -- --host %LAN_IP% --port %PORT% --strictPort --open --clearScreen false
if errorlevel 1 goto :failed
popd
exit /b 0

:node
echo 未找到 Node.js 或 npm，请安装 Node.js 22.12 以上版本后重试。
goto :error

:failed
echo 启动失败，请查看上方提示并检查依赖和端口 %PORT%。
:error
popd
pause
exit /b 1

:missing
echo 未找到 web 目录，请将启动脚本保留在项目根目录。
pause
exit /b 1
