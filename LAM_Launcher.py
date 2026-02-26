######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
#        The Main launcher           #
#                                    #
######################################

#! python3.13
import os, sys
from Modules import LogArchiveManager


def ArchiveMain(argv):
    #获取资源的绝对路径，兼容开发环境和PyInstaller打包环境
    if getattr(sys, "frozen", False):
        cfg = os.path.join(os.path.dirname(sys.executable), "machines.yaml")
    else:
        cfg = os.path.abspath("machines.yaml")
    with LogArchiveManager(cfg, argv) as lam:
        lam.run()


if __name__ == "__main__":
    ArchiveMain(sys.argv[1:])
