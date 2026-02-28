@echo off
:: Disable delayed expansion first to handle special characters
@setlocal disableDelayedExpansion
:: Switch to UTF-8 (suppress output)
chcp 65001 >nul 2>&1
:: Re-enable delayed expansion with safe parsing
@setlocal enabledelayedexpansion

:: ============================================
:: LAM_Launcher Central Dispatcher (Fixed Version)
:: Usage: lam_dispatcher.bat [RuleName] [Additional Parameters...]
:: ============================================

:: Path Configuration
set "BASE_DIR=C:\Valeo\Tools from Taoxi\LogFiles_Auto_CleanZip_Release"
set "LAM_EXE=!BASE_DIR!\LAM_Launcher\LAM_Launcher.exe"
set "LAM_DIR=!BASE_DIR!\LAM_Launcher"
set "CONFIG_FILE=!BASE_DIR!\LAM_Dispatcher\lam_config.ini"
set "LOG_DIR=!BASE_DIR!\LAM_Dispatcher\logs"
set "LOG_FILE=!LOG_DIR!\lam_%date:~0,4%%date:~5,2%%date:~8,2%.log"

:: Create Log Directory
if not exist "!LOG_DIR!" mkdir "!LOG_DIR!"

:: Check Rule Name Input
if "%~1"=="" (
    echo [!date! !time!] Error: No rule name specified >> "!LOG_FILE!"
    echo Error: Please specify a rule name
    echo Usage: %0 [RuleName]
    exit /b 1
)
set "TARGET_RULE=%~1"
shift

:: Check Config File Exists
if not exist "!CONFIG_FILE!" (
    echo [!date! !time!] Error: Config file not found - !CONFIG_FILE! >> "!LOG_FILE!"
    echo Error: Config file not found. Check path:
    echo !CONFIG_FILE!
    exit /b 1
)

:: ============================================
:: Core: Fixed Params Reading
:: ============================================
set "PARAMS="
set "IN_TARGET_SECTION=0"

:: Read config file line by line
for /f "usebackq delims=" %%a in ("!CONFIG_FILE!") do (
    set "LINE=%%a"
    
    :: Skip empty lines
    if not "!LINE!"=="" (
        
        :: Check if this is a section header [SectionName]
        echo !LINE! | findstr /r /c:"^ *\[.*\] *$" >nul
        if !errorlevel! equ 0 (
            :: Extract section name (remove brackets and spaces)
            for /f "tokens=1 delims=[]" %%b in ("!LINE!") do (
                set "CURRENT_SECTION=%%b"
            )
            
            :: Compare with target rule (case-insensitive)
            if /i "!CURRENT_SECTION!"=="!TARGET_RULE!" (
                set "IN_TARGET_SECTION=1"
            ) else (
                set "IN_TARGET_SECTION=0"
            )
        ) else (
            :: Not a section header, check if we're in target section
            if !IN_TARGET_SECTION! equ 1 (
                :: Look for params= line (case-insensitive)
                echo !LINE! | findstr /i "params=" >nul
                if !errorlevel! equ 0 (
                    :: Extract everything after params=
                    for /f "tokens=1,* delims==" %%c in ("!LINE!") do (
                        set "PARAMS=%%d"
                    )
                    goto :PARAMS_FOUND
                )
            )
        )
    )
)

:PARAMS_FOUND
:: Validate Params
if not defined PARAMS (
    echo [!date! !time!] Error: Params not found for rule !TARGET_RULE! >> "!LOG_FILE!"
    echo Error: Rule "!TARGET_RULE!" is not defined or has no params
    echo.
    echo Available Rules:
    findstr /b /c:"[" "!CONFIG_FILE!" | findstr /v "^$" | find /n /v ""
    exit /b 1
)

:: Debug: Show found params (can be removed in production)
echo Found params: !PARAMS!

:: ============================================
:: Execute LAM_Launcher
:: ============================================
echo [!date! !time!] Executing Rule: !TARGET_RULE! >> "!LOG_FILE!"
echo [!date! !time!] Params: !PARAMS! %* >> "!LOG_FILE!"

:: Switch to LAM Directory
cd /d "!LAM_DIR!" 2>nul
if errorlevel 1 (
    echo [!date! !time!] Error: Failed to enter directory !LAM_DIR! >> "!LOG_FILE!"
    echo Error: Cannot access directory - !LAM_DIR!
    exit /b 1
)

:: Check Executable
if not exist "!LAM_EXE!" (
    echo [!date! !time!] Error: LAM_Launcher.exe not found >> "!LOG_FILE!"
    echo Error: Executable not found - !LAM_EXE!
    exit /b 1
)

:: Run the program
echo ===== Starting Rule: !TARGET_RULE! =====
echo.
echo Command: "!LAM_EXE!" !PARAMS! %*
echo.

:: Execute with careful parameter handling
start "" /wait "!LAM_EXE!" !PARAMS! %*
set "EXIT_CODE=!errorlevel!"

:: Final Output
echo.
echo ===== Rule !TARGET_RULE! Completed. Exit Code: !EXIT_CODE! =====
echo [!date! !time!] Exit Code: !EXIT_CODE! >> "!LOG_FILE!"

endlocal
endlocal
exit /b !EXIT_CODE!