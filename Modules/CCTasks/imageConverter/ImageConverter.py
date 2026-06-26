######################################
#                                    #
#  ImageConverter - By Yingest       #
#                                    #
#  Convert BMP to other formats      #
#                                    #
######################################

from PIL import Image
import numpy as np
import cv2
import os


def convert_image(input_path, output_format='.png'):
    """
    将图像文件转换为指定格式
    
    Args:
        input_path: 输入图像文件路径
        output_format: 输出格式，支持 .bmp, .jpg, .jpeg, .png, .tiff, .webp
    
    Returns:
        0: 成功
        -1: 不支持的输出格式
        -2: 输入文件不存在
        -3: 转换过程中出现异常
    """
    # 支持的输出格式
    supported_formats = ['.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp']

    # 检查输出格式是否支持
    if not output_format.lower() in supported_formats:
        # print(
        #     f"Error: Unsupported output format '{output_format}'. Supported formats: {supported_formats}"
        # )
        return -1

    # 检查输入文件是否存在
    if not os.path.exists(input_path):
        # print(f"Error: Input file '{input_path}' does not exist.")
        return -2

    # 获取原始文件扩展名
    input_ext = os.path.splitext(input_path)[1].lower()
    # 生成输出文件路径
    base_path = os.path.splitext(input_path)[0]
    output_path = base_path + output_format
    # 确保输出格式正确
    save_format = output_format[1:].upper()  # 移除点并转为大写
    if save_format == 'JPG':
        save_format = 'JPEG'

    if input_ext == ".bin":
        sizeTemp = [[1920, 1536], [3840, 2160]]
        relsize = os.path.getsize(input_path)
        for size in sizeTemp:
            if relsize == size[0] * size[1] * 2:
                width = size[0]
                height = size[1]
        if 'width' not in locals() or 'height' not in locals():
            # print("Error: File size does not match expected dimensions.")
            return -2
        try:
            with open(input_path, mode='rb') as file:
                pixel_array = np.fromfile(file,
                                          dtype=">u2",
                                          count=width * height)
            min_val = np.min(pixel_array)
            max_val = np.max(pixel_array)
            normalized_array = ((pixel_array - min_val) / (max_val - min_val) *
                                255).astype(np.uint8)
            # Adjust the array size to match the image dimensions
            normalized_array = normalized_array.reshape((height, width))
            rgb_image = cv2.cvtColor(normalized_array.astype(np.uint8),
                                     cv2.COLOR_BayerGB2RGB)
            img = Image.fromarray(rgb_image)
            # 保存图像
            img.save(output_path, format=save_format)
        except Exception as e:
            # print(f"Error: {e}")
            return -3
        return 0
    else:
        try:
            # 打开图像
            with Image.open(input_path) as img:

                # 如果是JPG格式，确保RGB模式
                if output_format.lower() in ['.jpg', '.jpeg'
                                             ] and img.mode in ('RGBA', 'P'):
                    # 转换RGBA到RGB（去除alpha通道）
                    if img.mode == 'RGBA':
                        # 创建白色背景
                        background = Image.new('RGB', img.size,
                                               (255, 255, 255))
                        background.paste(
                            img, mask=img.split()[3])  # 使用alpha通道作为mask
                        img = background
                    elif img.mode == 'P':
                        img = img.convert('RGB')

                # 保存图像
                img.save(output_path, format=save_format)
                # print(f"Successfully converted: {input_path} -> {output_path}")

        except Exception as e:
            # print(f"Error during conversion: {e}")
            return -3

    return 0


def batch_convert_images(input_folder, output_format='.png', input_ext='.bmp'):
    """
    批量转换文件夹中的图像
    
    Args:
        input_folder: 输入文件夹路径
        output_format: 输出格式
        input_ext: 输入文件扩展名（默认.bmp）
    
    Returns:
        成功转换的文件数量
    """
    if not os.path.exists(input_folder):
        print(f"Error: Folder '{input_folder}' does not exist.")
        return 0

    # 收集所有指定扩展名的文件
    files_to_convert = []
    for file in os.listdir(input_folder):
        if file.lower().endswith(input_ext.lower()):
            files_to_convert.append(os.path.join(input_folder, file))

    if not files_to_convert:
        print(f"No {input_ext} files found in '{input_folder}'")
        return 0

    success_count = 0
    for file_path in files_to_convert:
        result = convert_image(file_path, output_format)
        if result == 0:
            success_count += 1
        print("-" * 50)

    print(
        f"Batch conversion completed: {success_count}/{len(files_to_convert)} files converted successfully."
    )
    return success_count


def convert_with_resize(input_path, output_format='.png', size=None):
    """
    转换图像并调整大小
    
    Args:
        input_path: 输入图像文件路径
        output_format: 输出格式
        size: 目标尺寸，格式为(width, height)
    
    Returns:
        0: 成功
        -1/ -2/ -3: 错误代码
    """
    if not os.path.exists(input_path):
        print(f"Error: Input file '{input_path}' does not exist.")
        return -2

    supported_formats = ['.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp']
    if not output_format.lower() in supported_formats:
        print(f"Error: Unsupported output format '{output_format}'")
        return -1

    try:
        with Image.open(input_path) as img:
            # 调整大小
            if size and len(size) == 2:
                img = img.resize(size, Image.Resampling.LANCZOS)
                print(f"Resized to {size[0]}x{size[1]}")

            # 处理JPG格式
            if output_format.lower() in ['.jpg', '.jpeg'
                                         ] and img.mode in ('RGBA', 'P'):
                if img.mode == 'RGBA':
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[3])
                    img = background
                elif img.mode == 'P':
                    img = img.convert('RGB')

            # 保存
            base_path = os.path.splitext(input_path)[0]
            output_path = base_path + output_format
            save_format = output_format[1:].upper()
            if save_format == 'JPG':
                save_format = 'JPEG'

            img.save(output_path, format=save_format)
            print(f"Converted and saved: {output_path}")

    except Exception as e:
        print(f"Error: {e}")
        return -3

    return 0


if __name__ == "__main__":
    # 单文件转换示例
    bmp_file = r'C:\Users\tding1\Downloads\RawImages\IC_SN_C030032614001FD0__20260522T034257015_34257181.bmp'

    # 基本转换 BMP -> PNG
    convert_image(bmp_file, '.jpg')

    # BMP -> JPG
    # convert_image(bmp_file, '.jpg')

    # 批量转换示例
    # batch_convert_images(r'C:\Users\tding1\Downloads\RawImages', '.png', '.bmp')

    # 转换并调整大小示例
    # convert_with_resize(bmp_file, '.jpg', size=(1920, 1080))

    # 使用示例
    print("ImageConverter Ready")
    print("使用方法：")
    print("1. 单文件转换: convert_image('file.bmp', '.png')")
    print("2. 批量转换: batch_convert_images('folder_path', '.jpg', '.bmp')")
    print(
        "3. 调整大小转换: convert_with_resize('file.bmp', '.png', size=(800, 600))")
