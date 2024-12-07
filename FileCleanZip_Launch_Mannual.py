#! python3.13
from LogFileAutoCleanZip import CleanZipMain, CleanTemp
from LogFileAutoCleanZip.simple_localization import local
import time


def main():
    wait = 10  # wait for people to review the window by seconds
    root_dir = r'C:\Users\tding1\Downloads\_Data - Copy'  # LogRootPath
    machine = 3  # 1->Gen6AA; 2->Gen6EOL; 3->Gen6.5General
    clean_t = 10  # Clean the Logs that exist longer than 'clean_remain' Seconds
    zip_t = 10  # Zip the Logs that exist longer than 'Logs_remain' Seconds
    zip_qty = 1  # how many folder will be zip when program excute one time
    # CleanZipMain(log 文件根路径，清理文件条件时间（>？秒），压缩文件条件时间（>？秒），单次压缩文件最大数量,机器类型）
    CleanZipMain(root_dir, [clean_t, zip_t, zip_qty], machine)
    CleanTemp()
    print(local['Wait'] % wait)
    time.sleep(wait)


if __name__ == "__main__":
    main()
