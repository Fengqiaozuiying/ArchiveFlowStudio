# src/core/image_converter.py
"""
图像转换 - 支持BMP到其他格式转换
"""

import os
import numpy as np
from PIL import Image
import cv2
from typing import Optional, Tuple, List


def convert_image(input_path: str, output_format: str = '.png') -> int:
    """
    转换图像文件
    
    Args:
        input_path: 输入文件路径
        output_format: 输出格式 (.bmp, .jpg, .jpeg, .png, .tiff, .webp)
        
    Returns:
        int: 0=成功, -1=不支持格式, -2=文件不存在, -3=转换异常
    """
    supported_formats = ['.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp']

    if output_format.lower() not in supported_formats:
        return -1

    if not os.path.exists(input_path):
        return -2

    input_ext = os.path.splitext(input_path)[1].lower()
    base_path = os.path.splitext(input_path)[0]
    output_path = base_path + output_format

    save_format = output_format[1:].upper()
    if save_format == 'JPG':
        save_format = 'JPEG'

    # 处理 .bin 文件 (原始图像数据)
    if input_ext == ".bin":
        return _convert_bin_to_image(input_path, output_path, save_format)

    # 处理标准图像格式
    try:
        with Image.open(input_path) as img:
            # 处理JPG格式
            if output_format.lower() in ['.jpg', '.jpeg'
                                         ] and img.mode in ('RGBA', 'P'):
                if img.mode == 'RGBA':
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[3])
                    img = background
                elif img.mode == 'P':
                    img = img.convert('RGB')

            img.save(output_path, format=save_format)
            return 0

    except Exception as e:
        print(f"转换失败: {e}")
        return -3


def _convert_bin_to_image(input_path: str, output_path: str,
                          save_format: str) -> int:
    """
    转换.bin文件为图像
    
    Args:
        input_path: 输入文件路径
        output_path: 输出文件路径
        save_format: 保存格式
        
    Returns:
        int: 0=成功, -2=文件不存在, -3=转换异常
    """
    # 支持的尺寸
    size_map = [
        (1920, 1536),  # 1920x1536
        (3840, 2160),  # 3840x2160
    ]

    file_size = os.path.getsize(input_path)
    width, height = None, None

    for w, h in size_map:
        if file_size == w * h * 2:  # 16位每像素
            width, height = w, h
            break

    if width is None or height is None:
        print(f"文件大小 {file_size} 不匹配任何已知尺寸")
        return -2

    try:
        with open(input_path, mode='rb') as file:
            pixel_array = np.fromfile(file, dtype=">u2", count=width * height)

        # 归一化
        min_val = np.min(pixel_array)
        max_val = np.max(pixel_array)
        normalized_array = ((pixel_array - min_val) / (max_val - min_val) *
                            255).astype(np.uint8)
        normalized_array = normalized_array.reshape((height, width))

        # 转换为RGB
        rgb_image = cv2.cvtColor(normalized_array.astype(np.uint8),
                                 cv2.COLOR_BayerGB2RGB)
        img = Image.fromarray(rgb_image)
        img.save(output_path, format=save_format)

        return 0

    except Exception as e:
        print(f"转换异常: {e}")
        return -3


def batch_convert_images(input_folder: str,
                         output_format: str = '.png',
                         input_ext: str = '.bmp') -> int:
    """
    批量转换图像
    
    Args:
        input_folder: 输入文件夹
        output_format: 输出格式
        input_ext: 输入扩展名
        
    Returns:
        int: 成功转换的数量
    """
    if not os.path.exists(input_folder):
        print(f"文件夹不存在: {input_folder}")
        return 0

    files_to_convert = []
    for file in os.listdir(input_folder):
        if file.lower().endswith(input_ext.lower()):
            files_to_convert.append(os.path.join(input_folder, file))

    if not files_to_convert:
        print(f"未找到 {input_ext} 文件")
        return 0

    success_count = 0
    for file_path in files_to_convert:
        result = convert_image(file_path, output_format)
        if result == 0:
            success_count += 1

    print(f"批量转换完成: {success_count}/{len(files_to_convert)}")
    return success_count


def convert_with_resize(input_path: str,
                        output_format: str = '.png',
                        size: Optional[Tuple[int, int]] = None) -> int:
    """
    转换并调整大小
    
    Args:
        input_path: 输入文件路径
        output_format: 输出格式
        size: 目标尺寸 (width, height)
        
    Returns:
        int: 0=成功, 其他=错误码
    """
    if not os.path.exists(input_path):
        return -2

    supported_formats = ['.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp']
    if output_format.lower() not in supported_formats:
        return -1

    try:
        with Image.open(input_path) as img:
            if size and len(size) == 2:
                img = img.resize(size, Image.Resampling.LANCZOS)

            if output_format.lower() in ['.jpg', '.jpeg'
                                         ] and img.mode in ('RGBA', 'P'):
                if img.mode == 'RGBA':
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[3])
                    img = background
                elif img.mode == 'P':
                    img = img.convert('RGB')

            base_path = os.path.splitext(input_path)[0]
            output_path = base_path + output_format
            save_format = output_format[1:].upper()
            if save_format == 'JPG':
                save_format = 'JPEG'

            img.save(output_path, format=save_format)
            return 0

    except Exception as e:
        print(f"转换失败: {e}")
        return -3
