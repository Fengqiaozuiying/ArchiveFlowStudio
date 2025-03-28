# This is a guess the number game.
from PIL import Image
import numpy as np
import cv2
import os


def convert_bin_to_jpeg(filePath, w_h=(1920, 1536)):
    # 遍历文件夹中的所有文件

    width = w_h[0]
    height = w_h[1]
    if not filePath.endswith('.bin'):
        return -1
    try:
        with open(filePath, mode='rb') as file:
            # 使用 '>u2' 表示大端字节序的无符号 16 位整数
            pixel_array = np.fromfile(file, dtype=">u2", count=width * height)
        # 归一化到 0 - 255 范围
        min_val = np.min(pixel_array)
        max_val = np.max(pixel_array)
        normalized_array = ((pixel_array - min_val) / (max_val - min_val) *
                            255).astype(np.uint8)
        # 调整数组形状为图像的宽度和高度
        normalized_array = normalized_array.reshape((height, width))

        rgb_image = cv2.cvtColor(normalized_array.astype(np.uint8),
                                 cv2.COLOR_BayerGB2RGB)

        pil_image = Image.fromarray(rgb_image)

        # 保存图片
        targetpath = filePath.replace('.bin', '.jpeg')
        pil_image.save(targetpath)
    except Exception as e:
        print(f"Error: {e}")
        return -1
    return 0


if __name__ == "__main__":
    # Replace 'raw_folder' with the actual path to your RAW images
    file_Path = r'C:\Users\tding1\Downloads\RawImages\\test.bin'

    # Call the main conversion function
    convert_bin_to_jpeg(file_Path)
