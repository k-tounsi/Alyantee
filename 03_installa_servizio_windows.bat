@echo off
cd /d "%~dp0"
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Esegui come Amministratore!
    pause
    exit /b 1
)
schtasks /create /tn "AlyanteMesIntelligence" /tr ""%~dp002_avvia_server.bat"" /sc onstart /ru SYSTEM /rl HIGHEST /f
schtasks /run /tn "AlyanteMesIntelligence"
netsh advfirewall firewall add rule name="Alyante MES BI 8080" dir=in action=allow protocol=TCP localport=8080
pause
