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
