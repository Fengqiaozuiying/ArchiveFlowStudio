######################################
# File Auto zip Main- By Yingest     #
#                                    #
#        The Main launcher           #
#                                    #
######################################

#! python3.13
import sys
from Modules import LogArchiveManager


def ArchiveMain(argv):
    # --*- Process Start -*--
    try:
        with LogArchiveManager("machines.yaml", argv) as lam:
            lam.copyclean()  # Start Clean
            lam.archive()  # Strat Zip process
            lam.remove_empty()  # Clean the empty folders caused by zip action.
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    ArchiveMain(sys.argv[1:])
