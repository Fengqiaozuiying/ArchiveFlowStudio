# src/utils/validators.py
"""
验证工具 - 输入验证函数
"""

import os
import re
from pathlib import Path
from typing import Union, Optional, List, Dict, Any

from .constants import INVALID_FILENAME_CHARS, SUPPORTED_ARCHIVE_TYPES, SUPPORTED_IMAGE_FORMATS


def validate_directory(path: Union[str, Path],
                       create: bool = False) -> tuple[bool, str]:
    """
    验证目录
    
    Args:
        path: 目录路径
        create: 如果不存在是否创建
        
    Returns:
        tuple[bool, str]: (是否有效, 错误信息)
    """
    if not path:
        return False, "路径不能为空"

    try:
        p = Path(path)
        if p.exists():
            if p.is_dir():
                return True, ""
            else:
                return False, f"路径已存在但不是目录: {path}"
        else:
            if create:
                try:
                    p.mkdir(parents=True, exist_ok=True)
                    return True, ""
                except Exception as e:
                    return False, f"创建目录失败: {e}"
            else:
                return False, f"目录不存在: {path}"
    except Exception as e:
        return False, f"路径验证失败: {e}"


def validate_path(path: Union[str, Path]) -> bool:
    """
    验证路径是否有效
    
    Args:
        path: 路径
        
    Returns:
        bool: 是否有效
    """
    try:
        return Path(path).exists()
    except Exception:
        return False


def validate_task_name(name: str) -> tuple[bool, str]:
    """
    验证任务名称
    
    Args:
        name: 任务名称
        
    Returns:
        tuple[bool, str]: (是否有效, 错误信息)
    """
    if not name or not name.strip():
        return False, "任务名称不能为空"

    name = name.strip()
    if len(name) > 100:
        return False, "任务名称不能超过100个字符"

    if re.search(INVALID_FILENAME_CHARS, name):
        return False, f"任务名称包含非法字符: {INVALID_FILENAME_CHARS}"

    return True, ""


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


def validate_zip_args(args: str) -> tuple[bool, str]:
    """
    验证7-Zip参数
    
    Args:
        args: 参数字符串
        
    Returns:
        tuple[bool, str]: (是否有效, 错误信息)
    """
    if not args:
        return True, ""  # 允许空参数

    # 基本格式检查
    if not re.match(r'^[a-zA-Z0-9\-_]+$', args):
        return False, "参数只能包含字母、数字、连字符和下划线"

    # 分割参数
    parts = args.split('-')
    valid_args = ['t', 'mx', 'mmt', 'md', 'mfb', 'm0', 'ms', 'mf']

    for part in parts:
        if part:
            # 检查参数格式
            if not any(part.startswith(va) for va in valid_args):
                return False, f"未知参数: -{part}"

    return True, ""


def validate_zip_qty(qty: int) -> tuple[bool, str]:
    """
    验证压缩数量
    
    Args:
        qty: 数量
        
    Returns:
        tuple[bool, str]: (是否有效, 错误信息)
    """
    if qty < 1:
        return False, "压缩数量必须大于0"
    if qty > 10000:
        return False, "压缩数量不能超过10000"
    return True, ""


def validate_time_value(value: int,
                        name: str,
                        min_val: int = 0,
                        max_val: int = 3600) -> tuple[bool, str]:
    """
    验证时间值
    
    Args:
        value: 时间值（秒）
        name: 参数名称
        min_val: 最小值
        max_val: 最大值
        
    Returns:
        tuple[bool, str]: (是否有效, 错误信息)
    """
    if value < min_val:
        return False, f"{name} 不能小于 {min_val} 秒"
    if value > max_val:
        return False, f"{name} 不能大于 {max_val} 秒"
    return True, ""


def validate_config(config: Dict[str, Any]) -> tuple[bool, List[str]]:
    """
    验证任务配置
    
    Args:
        config: 配置字典
        
    Returns:
        tuple[bool, List[str]]: (是否有效, 错误列表)
    """
    errors = []

    # 验证任务名称
    if 'task_name' in config:
        valid, msg = validate_task_name(config['task_name'])
        if not valid:
            errors.append(msg)
    else:
        errors.append("缺少 task_name")

    # 验证目录
    if 'directory' in config:
        valid, msg = validate_directory(config['directory'])
        if not valid:
            errors.append(f"directory: {msg}")
    else:
        errors.append("缺少 directory")

    # 验证压缩数量
    if 'zip_qty' in config:
        valid, msg = validate_zip_qty(config['zip_qty'])
        if not valid:
            errors.append(f"zip_qty: {msg}")

    # 验证压缩参数
    if 'zip_args' in config:
        valid, msg = validate_zip_args(config['zip_args'])
        if not valid:
            errors.append(f"zip_args: {msg}")

    # 验证时间参数
    time_params = [('cc_time', '清理时间'), ('zip_time', '压缩时间'),
                   ('wait_time', '等待时间')]
    for key, name in time_params:
        if key in config:
            valid, msg = validate_time_value(config[key], name)
            if not valid:
                errors.append(f"{key}: {msg}")

    return len(errors) == 0, errors


def validate_machine_config(machine: Dict[str, Any]) -> tuple[bool, List[str]]:
    """
    验证机器配置
    
    Args:
        machine: 机器配置字典
        
    Returns:
        tuple[bool, List[str]]: (是否有效, 错误列表)
    """
    errors = []
    required_keys = ['machine', 'directory', 'list_clean_saveDepth', 'ccTasks']

    for key in required_keys:
        if key not in machine:
            errors.append(f"缺少必要字段: {key}")

    if 'list_clean_saveDepth' in machine:
        depths = machine['list_clean_saveDepth']
        if not isinstance(depths, list) or len(depths) != 3:
            errors.append("list_clean_saveDepth 必须是包含3个整数的列表")
        else:
            if not (depths[0] >= depths[1] >= depths[2]):
                errors.append(
                    "深度设置必须满足: list_depth >= clean_depth >= save_depth")

    if 'ccTasks' in machine:
        cc_tasks = machine['ccTasks']
        if 'Tasks' not in cc_tasks:
            errors.append("ccTasks 缺少 Tasks 字段")
        if 'markDepth' not in cc_tasks:
            errors.append("ccTasks 缺少 markDepth 字段")

    return len(errors) == 0, errors


def validate_yaml_config(config: Dict[str, Any]) -> tuple[bool, List[str]]:
    """
    验证YAML配置
    
    Args:
        config: YAML配置字典
        
    Returns:
        tuple[bool, List[str]]: (是否有效, 错误列表)
    """
    errors = []
    required_keys = ['task_name', 'cc_zip_waitTime', 'zip_qty', 'machines']

    for key in required_keys:
        if key not in config:
            errors.append(f"YAML缺少必要字段: {key}")

    if 'machines' in config:
        if not isinstance(config['machines'], list) or len(
                config['machines']) == 0:
            errors.append("machines 必须是包含至少一个机器的列表")
        else:
            for i, machine in enumerate(config['machines']):
                valid, machine_errors = validate_machine_config(machine)
                if not valid:
                    errors.extend([f"机器 {i}: {e}" for e in machine_errors])

    if 'cc_zip_waitTime' in config:
        if not isinstance(config['cc_zip_waitTime'], list) or len(
                config['cc_zip_waitTime']) != 3:
            errors.append("cc_zip_waitTime 必须是包含3个整数的列表")

    return len(errors) == 0, errors
