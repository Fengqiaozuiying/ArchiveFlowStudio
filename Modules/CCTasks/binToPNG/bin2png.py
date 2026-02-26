######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
# The Core py for Convert Bin files  #
#                                    #
######################################

from PIL import Image
import numpy as np
import os


def convert_bin_to_bmp(filePath, type: str = '.png'):
    """
    将BIN文件转换为图像文件
    :param filePath: BIN文件路径
    :param type: 输出图像类型（.bmp, .jpg, .jpeg, .png）
    :return: 0成功，-1参数错误，-2处理错误
    """
    if not type.lower() in ['.bmp', '.jpg', '.jpeg', '.png']:
        return -1

    # 定义支持的图像尺寸 [宽度, 高度]
    sizeTemp = [[1920, 1536], [3840, 2160]]
    width = None
    height = None

    # 根据文件大小推断图像尺寸
    try:
        relsize = os.path.getsize(filePath)
        for size in sizeTemp:
            if relsize == size[0] * size[1] * 2:  # 2 bytes per pixel
                width = size[0]
                height = size[1]
                break

        if width is None or height is None:
            print(f"Error: Unknown image size for file size {relsize} bytes")
            return -2
    except OSError as e:
        print(f"Error: Cannot access file - {e}")
        return -2

    try:
        # 读取二进制文件
        with open(filePath, mode='rb') as file:
            pixel_array = np.fromfile(file, dtype=">u2", count=width * height)
        # 检查数据有效性
        if len(pixel_array) != width * height:
            print(
                f"Error: Expected {width * height} pixels, got {len(pixel_array)}"
            )
            return -2

        # 归一化到0-255范围
        min_val = np.min(pixel_array)
        max_val = np.max(pixel_array)

        # 避免除以零
        if max_val == min_val:
            normalized_array = np.zeros_like(pixel_array, dtype=np.uint8)
        else:
            # 使用安全的归一化方法
            range_val = float(max_val - min_val)
            # 先转换为float32避免溢出，然后归一化
            normalized_array = ((pixel_array.astype(np.float32) - min_val) /
                                range_val * 255)
            # 确保值在有效范围内
            normalized_array = np.clip(normalized_array, 0,
                                       255).astype(np.uint8)

        # 重塑为2D数组
        bayer_array = normalized_array.reshape((height, width))

        # 创建PIL图像并直接保存为灰度图（如果需要彩色需要额外的转换）
        # 注意：Bayer数据直接保存为灰度图可以查看原始数据
        pil_image = Image.fromarray(bayer_array, mode='L')

        # 生成输出文件名
        base_name = os.path.splitext(filePath)[0]
        targetpath = base_name + type

        # 保存图像
        pil_image.save(targetpath)
    except Exception as e:
        print(f"Error: {e}")
        return -2
    return 0


if __name__ == "__main__":
    # 使用示例
    file_Path = r'C:\Users\tding1\Downloads\RawImages\C0300D260350237F_5p6ms_DefectPixels_LightEnv_2026_2_26_9_47_49_307.bin'

    # Call the main conversion function
    convert_bin_to_bmp(file_Path)
