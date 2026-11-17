# src/utils/startup_manager.py
"""
Windows 开机自启管理器

通过注册表 HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run 实现。
不需要管理员权限。
"""

import sys
import os

APP_NAME_RUN = "AutoArchiveManager_Yingest"
_REG_SECURITY_PATH = r"Software\Yingest\AutoArchiveManager\Security"
_REG_TOKEN_KEY = "PasswordToken"


def _get_target_command() -> str:
    """获取开机启动时要执行的命令（exe 或 pythonww）。"""
    if getattr(sys, "frozen", False):
        exe_path = sys.executable
        work_dir = os.path.dirname(exe_path)
        return f'"{exe_path}"'
    else:
        project_root = os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))
        main_py = os.path.join(project_root, "src", "main.py")
        python_exe = sys.executable.replace("python.exe", "pythonw.exe")
        return f'"{python_exe}" "{main_py}"'


def is_auto_startup_enabled() -> bool:
    """查询当前是否已注册开机自启。"""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run",
                             0, winreg.KEY_READ)
        try:
            winreg.QueryValueEx(key, APP_NAME_RUN)
            return True
        except FileNotFoundError:
            return False
        finally:
            winreg.CloseKey(key)
    except Exception:
        return False


def set_auto_startup(enabled: bool) -> bool:
    """
    设置开机自启。

    Args:
        enabled: True = 开启，False = 关闭

    Returns:
        bool: 是否成功
    """
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run",
                             0, winreg.KEY_SET_VALUE)
        if enabled:
            cmd = _get_target_command()
            winreg.SetValueEx(key, APP_NAME_RUN, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME_RUN)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def get_registry_password_token() -> str:
    """读取注册表中存储的密码管控 token，不存在返回空字符串。"""
    if sys.platform != "win32":
        return ""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_SECURITY_PATH, 0,
                             winreg.KEY_READ)
        try:
            val, _ = winreg.QueryValueEx(key, _REG_TOKEN_KEY)
            return val if isinstance(val, str) else ""
        except FileNotFoundError:
            return ""
        finally:
            winreg.CloseKey(key)
    except FileNotFoundError:
        return ""
    except Exception:
        return ""


def set_registry_password_token(token: str) -> bool:
    """
    写入密码管控 token 到注册表。token 为空字符串则清除。
    """
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, _REG_SECURITY_PATH)
        if token:
            winreg.SetValueEx(key, _REG_TOKEN_KEY, 0, winreg.REG_SZ, token)
        else:
            try:
                winreg.DeleteValue(key, _REG_TOKEN_KEY)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False
