# src/utils/helpers.py
"""
辅助函数 - 通用工具函数
"""

import os
import re
import time
import shutil
from pathlib import Path
from typing import Union, Optional, List
from datetime import datetime

from .constants import TIME_FORMAT, DATE_FORMAT, FILE_TIME_FORMAT, KB, MB, GB, INVALID_FILENAME_CHARS


def format_size(size: int) -> str:
    """
    格式化文件大小
    
    Args:
        size: 字节数
        
    Returns:
        str: 格式化后的大小字符串
    """
    if size >= GB:
        return f"{size / GB:.2f} GB"
    elif size >= MB:
        return f"{size / MB:.2f} MB"
    elif size >= KB:
        return f"{size / KB:.2f} KB"
    else:
        return f"{size} B"


def get_file_size(path: Union[str, Path]) -> int:
    """
    获取文件大小
    
    Args:
        path: 文件路径
        
    Returns:
        int: 文件大小（字节）
    """
    try:
        return os.path.getsize(str(path))
    except (OSError, FileNotFoundError):
        return 0


def format_time(timestamp: Union[float, int]) -> str:
    """
    格式化时间戳
    
    Args:
        timestamp: Unix时间戳
        
    Returns:
        str: 格式化后的时间字符串
    """
    return time.strftime(TIME_FORMAT, time.localtime(timestamp))


def get_timestamp() -> str:
    """获取当前时间戳字符串"""
    return time.strftime(TIME_FORMAT, time.localtime())


def get_date_string() -> str:
    """获取当前日期字符串"""
    return time.strftime(DATE_FORMAT, time.localtime())


def get_file_time_string() -> str:
    """获取文件时间字符串（用于文件名）"""
    return time.strftime(FILE_TIME_FORMAT, time.localtime())


def ensure_directory(path: Union[str, Path]) -> bool:
    """
    确保目录存在
    
    Args:
        path: 目录路径
        
    Returns:
        bool: 是否成功
    """
    try:
        Path(path).mkdir(parents=True, exist_ok=True)
        return True
    except Exception:
        return False


def safe_remove(path: Union[str, Path],
                max_retries: int = 5,
                delay: float = 1.0) -> bool:
    """
    安全删除文件或目录
    
    Args:
        path: 路径
        max_retries: 最大重试次数
        delay: 重试间隔（秒）
        
    Returns:
        bool: 是否成功
    """
    path = Path(path)
    if not path.exists():
        return True

    for attempt in range(max_retries):
        try:
            if path.is_file():
                path.unlink()
            else:
                shutil.rmtree(path)
            return True
        except (OSError, PermissionError):
            if attempt < max_retries - 1:
                time.sleep(delay)
    return False


def safe_rename(src: Union[str, Path],
                dst: Union[str, Path],
                max_retries: int = 5,
                delay: float = 1.0) -> bool:
    """
    安全重命名
    
    Args:
        src: 源路径
        dst: 目标路径
        max_retries: 最大重试次数
        delay: 重试间隔（秒）
        
    Returns:
        bool: 是否成功
    """
    src = Path(src)
    dst = Path(dst)

    if not src.exists():
        return False

    # 如果目标存在，先删除
    if dst.exists():
        if not safe_remove(dst, max_retries, delay):
            return False

    for attempt in range(max_retries):
        try:
            src.rename(dst)
            return True
        except (OSError, PermissionError):
            if attempt < max_retries - 1:
                time.sleep(delay)
    return False


def get_machine_name(config_path: Union[str, Path], index: int) -> str:
    """
    从配置文件获取机器名称
    
    Args:
        config_path: 配置文件路径
        index: 机器索引
        
    Returns:
        str: 机器名称
    """
    try:
        import yaml
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            machines = config.get('machines', [])
            if 0 <= index < len(machines):
                return machines[index].get('machine', f'机器{index}')
    except Exception:
        pass
    return f'机器{index}'


def truncate_path(path: Union[str, Path],
                  max_length: int = 60,
                  ellipsis: str = "...") -> str:
    """
    截断路径
    
    Args:
        path: 路径
        max_length: 最大长度
        ellipsis: 省略号
        
    Returns:
        str: 截断后的路径
    """
    path_str = str(path)
    if len(path_str) <= max_length:
        return path_str

    # 保留开头和结尾
    half = (max_length - len(ellipsis)) // 2
    return path_str[:half] + ellipsis + path_str[-half:]


def is_valid_path(path: Union[str, Path]) -> bool:
    """
    检查路径是否有效
    
    Args:
        path: 路径
        
    Returns:
        bool: 是否有效
    """
    try:
        p = Path(path)
        return p.exists() and p.is_dir()
    except Exception:
        return False


def is_valid_filename(filename: str) -> bool:
    """
    检查文件名是否有效
    
    Args:
        filename: 文件名
        
    Returns:
        bool: 是否有效
    """
    if not filename:
        return False
    return not bool(re.search(INVALID_FILENAME_CHARS, filename))


def sanitize_filename(filename: str, replacement: str = "_") -> str:
    """
    清理文件名中的非法字符
    
    Args:
        filename: 文件名
        replacement: 替换字符
        
    Returns:
        str: 清理后的文件名
    """
    return re.sub(INVALID_FILENAME_CHARS, replacement, filename)


def parse_size_string(size_str: str) -> Optional[int]:
    """
    解析大小字符串 (如 "10MB", "1.5GB")
    
    Args:
        size_str: 大小字符串
        
    Returns:
        Optional[int]: 字节数，解析失败返回None
    """
    size_str = size_str.strip().upper()
    units = {'B': 1, 'KB': KB, 'MB': MB, 'GB': GB}

    for unit, multiplier in units.items():
        if size_str.endswith(unit):
            try:
                value = float(size_str[:-len(unit)].strip())
                return int(value * multiplier)
            except ValueError:
                return None

    # 没有单位，尝试解析为数字（假设为MB）
    try:
        return int(float(size_str) * MB)
    except ValueError:
        return None


def get_relative_path(path: Union[str, Path], base: Union[str, Path]) -> str:
    """
    获取相对路径
    
    Args:
        path: 目标路径
        base: 基础路径
        
    Returns:
        str: 相对路径
    """
    try:
        return str(Path(path).relative_to(Path(base)))
    except ValueError:
        return str(path)


def split_path(path: Union[str, Path]) -> List[str]:
    """
    拆分路径为部分列表
    
    Args:
        path: 路径
        
    Returns:
        List[str]: 路径部分列表
    """
    p = Path(path)
    parts = []
    for part in p.parts:
        if part:
            parts.append(part)
    return parts


def get_file_extension(path: Union[str, Path]) -> str:
    """
    获取文件扩展名
    
    Args:
        path: 文件路径
        
    Returns:
        str: 扩展名（包含点）
    """
    return Path(path).suffix.lower()


def get_file_name_without_extension(path: Union[str, Path]) -> str:
    """
    获取不带扩展名的文件名
    
    Args:
        path: 文件路径
        
    Returns:
        str: 文件名（不含扩展名）
    """
    return Path(path).stem


def is_within_time_range(timestamp: float, seconds: int) -> bool:
    """
    检查时间戳是否在指定秒数内
    
    Args:
        timestamp: 时间戳
        seconds: 秒数
        
    Returns:
        bool: 是否在范围内
    """
    return (time.time() - timestamp) <= seconds
