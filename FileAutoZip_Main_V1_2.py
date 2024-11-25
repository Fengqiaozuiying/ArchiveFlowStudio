#! python3.11
import os
from FileAutoZip_Core_V1_2 import log_folder_dirs as LFD


class locker:

    def __init__(self, root_path: str):
        self.root_path = root_path
        self.working = self.root_path + "\\Archiving_By_Yingestech.txt"
        self.check = self.__check_or_create()

    def __check_or_create(self):
        if os.path.exists(self.working):
            try:
                os.remove(self.working)
            except:
                return False

        with open(self.working, 'a+', encoding='utf-8') as fs:
            fs.write(
                "This file representation that the archiving activity is working!!!--By Yingestech"
            )
        self.open_working = open(self.working)
        return True

    def release(self):
        if self.check:
            self.open_working.close()
            os.remove(self.working)


def AAmain(log_root_dir: str,
           clean_remain: int,
           logs_Remain: int,
           zips_in_one_time: int = 5):
    """AA Main

    Args:
        log_root_dir (_type_): Root Folder of logs
        clean_remain (_type_): Clean time Seconds
        logs_Remain (_type_): Archive Time Seconds
        zips_in_one_time (int, optional): To zip qty. Defaults to 5.
    """

    if zips_in_one_time < 0:
        print("错误:参数'zips_in_one_time'<0")
        return
    lock = locker(log_root_dir)
    if not lock.check:
        print("另一线程正在工作! 请稍后再试!")
        return

    # Get the list folder
    folder_lists = LFD(log_root_dir, 4, 2)
    # Clean Sweep folder
    print("开始清理Sweep图像...")
    (cleaned, skipped,
     allc) = folder_lists.clean_folders(clean_remain,
                                        ['', 'Sweep_[1-9]+', '([^\s]+\.bmp)$'],
                                        1)
    if cleaned > 0:
        print("清理了%s张时间超过%.2f分钟的图片" % (cleaned, (clean_remain / 60)))
    elif cleaned == 0:
        print("没有可清理的文件")
    if skipped > 0:
        print(" %s 个文件清理遇到问题后跳过" % skipped)
    if zips_in_one_time == 0 and cleaned >= 0:
        print("压缩任务设置为0!")
    elif cleaned >= 0:
        archived = folder_lists.sevenzips(logs_Remain, zips_in_one_time)
        if archived == -1:
            print("发生错误，压缩进程停止")
        elif archived == -2:
            print("另一线程正在工作! 请稍后再试!\n")
        elif archived == 0:
            print("没有符合压缩条件的文件夹")
        else:
            print("%s 个文件压缩成功" % archived)
    lock.release()


def EOLMain(log_root_dir: str,
            clean_remain: int,
            logs_Remain: int,
            zips_in_one_time: int = 5):
    """AA Main

    Args:
        log_root_dir (_type_): Root Folder of logs
        clean_remain (_type_): Clean time Seconds
        logs_Remain (_type_): Archive Time Seconds
        zips_in_one_time (int, optional): To zip qty. Defaults to 5.
    """

    if zips_in_one_time < 0:
        print("错误:参数'zips_in_one_time'<0")
        return
    lock = locker(log_root_dir)
    if not lock.check:
        print("另一线程正在工作! 请稍后再试!")
        return

    # Get the list folder
    folder_lists = LFD(log_root_dir, 5, 3)
    # Clean Sweep folder
    print("开始清理FE复制的图像...")
    (cleaned, skipped,
     allc) = folder_lists.clean_folders(clean_remain, ['([^\s]+___EN\.bmp)$'],
                                        0)
    if cleaned > 0:
        print("清理了%s张时间超过%.2f分钟的图片" % (cleaned, (clean_remain / 60)))
    elif cleaned == 0:
        print("没有可清理的文件")
    if skipped > 0:
        print(" %s 个文件清理遇到问题后跳过" % skipped)
    if zips_in_one_time == 0 and cleaned >= 0:
        print("压缩任务设置为0!")
    elif cleaned >= 0:
        archived = folder_lists.sevenzips(logs_Remain, zips_in_one_time)
        if archived == -1:
            print("发生错误，压缩进程停止")
        elif archived == -2:
            print("另一线程正在工作! 请稍后再试!\n")
        elif archived == 0:
            print("没有符合压缩条件的文件夹")
        else:
            print("%s 个文件压缩成功" % archived)
    lock.release()


if __name__ == "__main__":
    log_root_dir = r'C:\Users\tding1\Desktop\EOL'
    EOLMain(log_root_dir, 10, 11, 1)
