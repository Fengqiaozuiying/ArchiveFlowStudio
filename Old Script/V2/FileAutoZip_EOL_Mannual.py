from FileAutoZip_Main_V1_2 import EOLMain as FileAutoZip
from TempClean import CleanTemp
import time


def main():
    wait_time = 10
    log_root_dir = r'C:\Users\tding1\Desktop\TestResults'
    # AAmain(log 文件根路径，清理文件条件时间（>？秒），压缩文件条件时间（>？秒），单次压缩文件最大数量）
    FileAutoZip(log_root_dir, 5, 10, 5)
    CleanTemp()
    print('程序执行已完成，%s S 后自动退出' % wait_time)
    time.sleep(wait_time)


if __name__ == "__main__":
    main()
