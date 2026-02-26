// one dir ,need to copy yaml file to dist folder manually, or use below command to generate one dir package
  pyinstaller --onedir --name LAM_Launcher --icon=LogArchiveManager.ico --add-data "Modules/Sevenzip/7z2409-extra;Modules/Sevenzip/7z2409-extra" --add-data "Modules/simple_localization/localization;Modules/simple_localization/localization" LAM_Launcher.py
