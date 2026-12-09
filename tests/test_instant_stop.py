import os
import time
import shutil
import threading
import pytest
from unittest.mock import Mock, MagicMock

from src.core.control_event import ControlEvent
from src.core.errors import ArchiveInterruptedError
from src.core.archive_file_traversal import LogFolderDir
from src.core.core_Modules.file_archiver import FileArchiver
from src.core.core_Modules.file_handler import FileHandler
from src.resources.Modules.Image_Compressor.image_compressor import (
    ImageCompress,
    MODULE_TRANSLATIONS,
    execute as image_compress_execute,
)
from src.resources.Modules.Test_Module.test_module import execute as tm_execute
from PIL import Image


@pytest.fixture
def test_dirs(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    target = tmp_path / "target"
    target.mkdir()
    return source, target


def test_control_event_cancel_hook():
    """Verify that the cancel hook is called immediately."""
    control = ControlEvent()
    mock_hook = Mock()

    control.register_cancel_hook(mock_hook)
    control.request_stop()

    mock_hook.assert_called_once()


def test_file_copy_cancellation(test_dirs):
    """Verify that a long file copy is interrupted instantly."""
    source_dir, target_dir = test_dirs
    large_file = source_dir / "large_file.bin"
    target_file = target_dir / "large_file.bin"

    # Create a large dummy file (10MB)
    with open(large_file, "wb") as f:
        f.write(os.urandom(10 * 1024 * 1024))

    control = ControlEvent()
    ctx = MagicMock()
    handler = FileHandler(
        str(source_dir),
        [],
        ctx,
        control=control
    )

    def delayed_stop():
        time.sleep(0.05)
        control.request_stop()

    def run_copy():
        try:
            handler._copy_with_cancellation(str(large_file), str(target_file))
        except ArchiveInterruptedError:
            pass

    copy_thread = threading.Thread(target=run_copy)
    stop_thread = threading.Thread(target=delayed_stop)

    start_time = time.time()
    copy_thread.start()
    stop_thread.start()

    copy_thread.join()
    stop_thread.join()

    elapsed = time.time() - start_time

    assert elapsed < 0.5, "Copy was not interrupted quickly enough."
    assert not os.path.exists(target_file), "Incomplete target file was not cleaned up."


def test_archive_cancellation(test_dirs):
    """Verify that an archive process responds to cancellation."""
    source_dir, target_dir = test_dirs
    for i in range(5):
        with open(source_dir / f"file{i}.txt", "w", encoding="utf-8") as f:
            f.write(f"content {i}")

    control = ControlEvent()
    ctx = MagicMock()
    folder = LogFolderDir(directory=source_dir.parent, relative_path=[source_dir.name])

    archiver = FileArchiver(
        folder=folder,
        zip_opts=["-t7z"],
        target_path=str(target_dir),
        ctx=ctx,
        control=control
    )

    cancel_called = []
    def hook():
        cancel_called.append(True)

    control.register_cancel_hook(hook)
    control.request_stop()

    assert cancel_called == [True], "Cancel hook should be called upon stop request"
    assert control.stop_requested, "Stop should be marked requested"


def test_image_compress_pre_conversion_cancellation(test_dirs):
    """Verify that ImageCompress._perform_action raises ArchiveInterruptedError if stopped before conversion."""
    source_dir, _ = test_dirs
    bmp_path = source_dir / "sample.bmp"
    Image.new("RGB", (4, 4), (255, 0, 0)).save(bmp_path, format="BMP")

    control = ControlEvent()
    control.request_stop()
    ctx = MagicMock()
    ctx.mtr.side_effect = lambda key: key

    compressor = ImageCompress(str(source_dir), [], ctx, control=control)

    with pytest.raises(ArchiveInterruptedError):
        compressor._perform_action(
            str(bmp_path),
            ("CompressBMP", "jpg", 0, [r".*"]),
            [],
            bmp_path.name
        )

    assert bmp_path.exists(), "Original file should not be removed"
    assert not (source_dir / "sample.jpg").exists(), "Target file should not exist"


def test_image_compress_cleanup_on_interruption(test_dirs, monkeypatch):
    """Verify that ImageCompress cleans up uncompleted output file if interrupted during conversion."""
    source_dir, _ = test_dirs
    bmp_path = source_dir / "sample.bmp"
    Image.new("RGB", (4, 4), (255, 0, 0)).save(bmp_path, format="BMP")
    out_path = source_dir / "sample.jpg"

    control = ControlEvent()
    ctx = MagicMock()
    ctx.mtr.side_effect = lambda key: key
    compressor = ImageCompress(str(source_dir), [], ctx, control=control)

    def mock_convert(input_path, output_format):
        # Simulate partial creation of output file before stop request
        with open(out_path, "wb") as f:
            f.write(b"partial image data")
        control.request_stop()
        return 0, ""

    monkeypatch.setattr(
        "src.resources.Modules.Image_Compressor.image_compressor.convert_image_with_error",
        mock_convert
    )

    with pytest.raises(ArchiveInterruptedError):
        compressor._perform_action(
            str(bmp_path),
            ("CompressBMP", "jpg", 0, [r".*"]),
            [],
            bmp_path.name
        )

    assert not out_path.exists(), "Incomplete output file should have been cleaned up"
    assert bmp_path.exists(), "Original file should not be deleted when interrupted"


def test_image_compress_execute_handles_interruption(test_dirs, monkeypatch):
    """Verify that execute() handles ArchiveInterruptedError properly."""
    source_dir, _ = test_dirs
    folder = Mock(orig_path=str(source_dir), relative_path=[], m_time=time.time())
    ctx = MagicMock()
    ctx.debug = False
    ctx.mtr.side_effect = lambda key: MODULE_TRANSLATIONS.get(key, key)
    manager = Mock(module_context=ctx, control=ControlEvent())
    manager._check_interrupted.return_value = False

    def mock_run(*args, **kwargs):
        raise ArchiveInterruptedError()

    monkeypatch.setattr(ImageCompress, "run", mock_run)

    image_compress_execute(
        folder,
        manager,
        {
            "time_threshold": 0,
            "task_lists": [{
                "name": "CompressBMP",
                "format": "jpg",
                "remaining": 0,
                "matchs": [r".*"],
            }],
        }
    )

    ctx.log.assert_any_call(MODULE_TRANSLATIONS["Task_Interrupt"])
    status = folder.set_module_status.call_args.kwargs
    assert status["success"] is False
    assert status["all_done"] is False


def test_test_module_execute_raises_interrupted_error(tmp_path):
    """Verify that test_module.execute raises ArchiveInterruptedError when manager._check_interrupted() is True."""
    folder = Mock(orig_path=str(tmp_path), relative_path=[], m_time=time.time())
    ctx = MagicMock()
    ctx.mtr.side_effect = lambda key: key
    manager = Mock(module_context=ctx)
    manager._check_interrupted.return_value = True

    settings = {
        "scan_duration_seconds": 1.0,
        "process_duration_seconds": 1.0,
        "tick_interval": 0.01,
    }

    with pytest.raises(ArchiveInterruptedError, match="被用户中断"):
        tm_execute(folder, manager, settings)

    ctx.log.assert_any_call("被用户中断")


@pytest.mark.parametrize("phase", [1, 2, 3, 4])
def test_test_module_execute_interrupted_in_all_phases(tmp_path, phase):
    """Verify that test_module.execute raises ArchiveInterruptedError across all execution phases."""
    child_file = tmp_path / "child.txt"
    child_file.write_text("hello", encoding="utf-8")

    folder = Mock(orig_path=str(tmp_path), relative_path=[], m_time=time.time())
    ctx = MagicMock()
    ctx.mtr.side_effect = lambda key: key
    manager = Mock(module_context=ctx)

    if phase == 1:
        settings = {"scan_duration_seconds": 1.0, "tick_interval": 0.01}
        manager._check_interrupted.return_value = True
    elif phase == 2:
        settings = {"scan_duration_seconds": 0.0, "tick_interval": 0.01}
        manager._check_interrupted.return_value = True
    elif phase == 3:
        empty_dir = tmp_path / "empty_p3"
        empty_dir.mkdir()
        folder.orig_path = str(empty_dir)
        settings = {"scan_duration_seconds": 0.0, "process_duration_seconds": 1.0, "tick_interval": 0.01}
        manager._check_interrupted.return_value = True
    else:  # phase == 4
        empty_dir = tmp_path / "empty_p4"
        empty_dir.mkdir()
        folder.orig_path = str(empty_dir)
        settings = {
            "scan_duration_seconds": 0.0,
            "process_duration_seconds": 0.0,
            "simulate_error_count": 2,
            "tick_interval": 0.01,
        }
        manager._check_interrupted.side_effect = [False, True]

    with pytest.raises(ArchiveInterruptedError, match="被用户中断"):
        tm_execute(folder, manager, settings)

    ctx.log.assert_any_call("被用户中断")


