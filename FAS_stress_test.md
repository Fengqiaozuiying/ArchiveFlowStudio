# ArchiveFlow Studio 压力测试步骤

本文说明如何在另一台 Windows 电脑上测试打包后的软件。测试机不需要安装 Python；使用 PowerShell 生成测试数据、运行发布版程序并采集进程指标。完成后可将 CSV、脱敏后的日志和测试摘要反馈给开发人员，用于定位瓶颈和后续优化。

## 1. 准备独立的测试副本

1. 在开发电脑上使用要测试的最新代码重新打包。打包配置见 [ArchiveFlowStudio.spec](./ArchiveFlowStudio.spec)；测试机需要收到完整的发布目录，包括 `ArchiveFlowStudio.exe` 和 `_internal`，不能只拷贝 exe。
2. 将发布目录复制到测试机的独立位置，例如 `C:\AFS-Stress\App`。**不要把日常使用的 `config`、任务配置或真实数据一起复制过去**；让测试副本使用自己的配置。
3. 在测试机创建专用目录：

```powershell
New-Item -ItemType Directory -Force `
  C:\AFS-Stress\results, `
  C:\AFS-Stress\logs, `
  C:\AFS-Stress\output | Out-Null
```

确认测试数据和程序输出都放在 `C:\AFS-Stress` 下。不要选择真实日志、系统目录或网络共享目录。磁盘至少预留约 **3 GB**，大型测试会同时占用输入和输出空间。

## 2. 创建逐步增大的测试数据

下面的脚本会生成一级目录和混合大小的随机文件。每一轮都用不同的目录名，以免前一轮的归档结果影响后一轮。

```powershell
$root = 'C:\AFS-Stress\run-small\source'
$folderCount = 10
$filesPerFolder = 20

New-Item -ItemType Directory -Force $root | Out-Null
$rng = [System.Random]::new(20261201)
$totalBytes = 0

for ($f = 1; $f -le $folderCount; $f++) {
    $folder = Join-Path $root ('folder_{0:D3}' -f $f)
    New-Item -ItemType Directory -Force $folder | Out-Null

    for ($i = 1; $i -le $filesPerFolder; $i++) {
        switch ($i % 3) {
            0 { $size = 1KB }
            1 { $size = 64KB }
            default { $size = 256KB }
        }

        $bytes = New-Object byte[] $size
        $rng.NextBytes($bytes)
        $file = Join-Path $folder ('file_{0:D4}.bin' -f $i)
        [System.IO.File]::WriteAllBytes($file, $bytes)
        $totalBytes += $size
    }
}

Write-Host "文件数: $($folderCount * $filesPerFolder)"
Write-Host ("输入数据: {0:N1} MB" -f ($totalBytes / 1MB))
Write-Host "源目录: $root"
```

按下面的规模逐轮运行，每轮修改脚本中的 `root`、`folderCount` 和 `filesPerFolder`：

| 阶段 | 目录数 | 每目录文件数 | 约文件数 |
|---|---:|---:|---:|
| 小规模 | 10 | 20 | 200 |
| 中规模 | 50 | 40 | 2,000 |
| 大规模 | 90 | 100 | 9,000 |

任务配置中的 `max_scan_folders` 会被限制在 99 以内，因此先按最多 90 个一级目录准备。若日志显示扫描目录被截断，记录日志并停止该轮，不要为了追求更大数字直接改程序限制。

## 3. 在测试副本里创建专用任务

启动 `C:\AFS-Stress\App\ArchiveFlowStudio.exe`，在 GUI 里创建测试任务。每一轮建议建一个单独的任务，例如 `STRESS-SMALL`、`STRESS-MEDIUM`、`STRESS-LARGE`。

配置时：

- 源目录指向对应轮次的 `source` 目录。
- 打开任务日志，并把日志位置设置为 `C:\AFS-Stress\logs`。
- 关闭自动清理、删除源文件等选项。
- 如果模块支持复制/压缩结果，将输出位置设为 `C:\AFS-Stress\output`，并关闭“处理后删除原文件”之类的选项。
- 暂时关闭循环调度，避免任务在你不注意时再次启动。
- 第一轮只启用你要测的模块；不要同时测试多个模块，否则不容易定位瓶颈。

任务的命令行入口是 `--name`，但此 exe 是无控制台窗口的 GUI 打包版。第一次测试建议从 GUI 手动启动任务，方便同时观察进度、错误提示和界面响应。项目 README 中也记录了 CLI 入口和打包目录说明：[README.md](./README.md)。

## 4. 采集进程资源数据

任务运行前，另开一个 PowerShell 窗口，执行下面的采集循环。它每 5 秒记录一次进程 CPU 累计时间、内存、线程数和句柄数；按 `Ctrl+C` 结束。

```powershell
$csv = 'C:\AFS-Stress\results\process-small.csv'

while ($true) {
    $timestamp = (Get-Date).ToString('o')
    $processes = Get-Process -Name ArchiveFlowStudio `
        -ErrorAction SilentlyContinue

    foreach ($process in $processes) {
        [pscustomobject]@{
            Timestamp  = $timestamp
            PID        = $process.Id
            CPUSeconds = $process.CPU
            WorkingSetMB = [math]::Round($process.WorkingSet64 / 1MB, 1)
            PrivateMB  = [math]::Round($process.PrivateMemorySize64 / 1MB, 1)
            Threads    = $process.Threads.Count
            Handles    = $process.HandleCount
        } | Export-Csv -Path $csv -NoTypeInformation -Append -Encoding UTF8
    }

    Start-Sleep -Seconds 5
}
```

每轮使用不同 CSV 文件名，例如 `process-medium.csv`。短任务可能在采样间隔内结束；遇到这种情况，以任务日志中的耗时为准。项目现有的 [perf_monitor.py](./src/gui/sticky/perf_monitor.py) 主要用于显示系统性能，不替代这里对**应用进程**的持续记录。

## 5. 按顺序执行测试

1. **小规模基线**：运行 200 个文件，确认配置正确、输出正确、没有误删或误写。
2. **中规模吞吐**：运行 2,000 个文件，记录耗时、成功/失败数量、峰值内存，以及 GUI 是否还能正常响应。
3. **大规模压力**：确认磁盘空间充足后再运行 9,000 个文件。运行期间观察程序是否卡死、内存是否持续增长、日志是否出现异常。
4. **并发测试**：先为任务准备不同的源目录和输出目录，然后在应用设置里把最大并发任务数设为 2，从 GUI 同时启动两个任务；稳定后再考虑 4 个。不要让多个任务写入同一个源目录或输出目录。
5. **长时间测试**：使用全新的临时数据重复运行约 2 小时，记录每轮耗时和每轮结束后的内存。不要重复使用已经被移动、压缩或清理过的目录。
6. **控制操作测试**：在临时数据上分别测试暂停/继续和停止。记录操作后多久生效、界面是否冻结、任务状态是否正确。
7. 每轮结束后检查任务日志和输出文件。不要在测试机上故意填满磁盘；需要测异常路径时，可以用少量文件或明确可控的临时目录模拟。

## 6. 记录测试机配置和结果

运行前记录 Windows 版本、CPU、内存和测试盘剩余空间：

```powershell
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, BuildNumber, TotalVisibleMemorySize

Get-CimInstance Win32_Processor |
    Select-Object Name, NumberOfCores, NumberOfLogicalProcessors

Get-Volume -DriveLetter C |
    Select-Object DriveLetter, Size, SizeRemaining
```

每轮至少填写这些数据：

| 项目 | 示例 |
|---|---|
| 软件版本/打包日期 | 2026-12-01 构建 |
| 任务和模块 | STRESS-MEDIUM / 文件压缩 |
| 输入规模 | 50 个目录、2,000 个文件、约 210 MB |
| 并发数 | 1 |
| 用时 | 8 分 32 秒 |
| 峰值 Private MB | 从 CSV 读取 |
| 结果 | 成功数、失败数、是否卡死/误处理 |
| 其他 | 是否操作迟缓、错误发生时间 |

把 `process-*.csv`、对应任务日志和这张摘要表反馈给开发人员即可。**不要发送真实任务配置、口令、个人文件名、用户名或网络路径**；日志里如果有这些信息，请先脱敏。
