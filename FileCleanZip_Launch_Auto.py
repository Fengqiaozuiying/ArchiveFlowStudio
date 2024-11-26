#! python3.13
from LogFileAutoCleanZip import CleanZipMain


def main():
    root_dir = r'C:\Users\tding1\Downloads\_Data - Copy'  #LogRootPath
    machine = 3  #1->Gen6AA; 2->Gen6EOL; 3->Gen6.5General
    clean_remain = 10  #Clean the Logs that exist longer than 'clean_remain' Seconds
    zip_remain = 10  #Zip the Logs that exist longer than 'Logs_remain' Seconds
    zip_qty = 1  # how many folder will be zip when program excute one time
    # CleanZipMain(log 文件根路径，[清理文件条件时间（>？秒），压缩文件条件时间（>？秒），单次压缩文件最大数量],机器类型）
    CleanZipMain(root_dir, [clean_remain, zip_remain, zip_qty], machine)


if __name__ == "__main__":
    main()
