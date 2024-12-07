import os
import shutil
from .simple_localization import local


def CleanTemp():
    deleteFileCount = 0
    deleteFolderCount = 0
    folder = 'C:/Users/' + os.getlogin() + '/AppData/Local/Temp'
    print(local['StartCleanTemp'])
    for the_file in os.listdir(folder):
        file_path = os.path.join(folder, the_file)
        indexNo = file_path.find('\\')
        itemName = file_path[indexNo + 1:]
        try:
            if os.path.isfile(file_path):
                os.unlink(file_path)
                print('' % itemName)
                deleteFileCount = deleteFileCount + 1

            elif os.path.isdir(file_path):
                if file_path.__contains__('chocolatey'): continue
                shutil.rmtree(file_path)
                print(local['Delete'] % itemName)
                deleteFolderCount = deleteFolderCount + 1

        except Exception as e:
            print(local['Refuse'] % itemName)
    print(local['TempCleanResult'] %
          (folder, deleteFileCount, deleteFolderCount))
    return


if __name__ == "__main__":
    CleanTemp()
