"""import os
import time
import shutil
import threading
import pytest
from unittest.mock import Mock, MagicMock

from src.core.control_event import ControlEvent
from src.core.errors import ArchiveInterruptedError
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

    # Create a large dummy file
    with open(large_file, "wb") as f:
        f.write(os.urandom(10 * 1024 * 1024))  # 10MB

    control = ControlEvent()
    ctx = MagicMock()
    handler = FileHandler(
        path=str(source_dir),
        relative_path=[],
        ctx=ctx,
        control=control
    )

    def delayed_stop():
        time.sleep(0.1)
        control.request_stop()

    copy_thread = threading.Thread(
        target=handler._copy_with_cancellation,
        args=(str(large_file), str(target_file))
    )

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
    """Verify that a long archive process is interrupted instantly."""
    source_dir, _ = test_dirs
    # Create some files to archive
    for i in range(5):
        with open(source_dir / f"file{i}.txt", "w") as f:
            f.write(f"content {i}")

    control = ControlEvent()
    ctx = MagicMock()
    archiver = FileArchiver(
        path=str(source_dir),
        ctx=ctx,
        control=control,
        compress_level=1,
        target_path=str(test_dirs[1])
    )
    
    def delayed_stop():
        time.sleep(0.2)
        control.request_stop()

    archive_thread = threading.Thread(target=archiver.run)
    stop_thread = threading.Thread(target=delayed_stop)

    start_time = time.time()
    archive_thread.start()
    stop_thread.start()

    archive_thread.join()
    stop_thread.join()

    elapsed = time.time() - start_time
    
    assert elapsed < 0.5, "Archive process was not interrupted quickly enough."
    
    # Check that no partial archive file is left
    archives = list(test_dirs[1].glob("*.7z"))
    assert not archives, "Partial archive file was not cleaned up."
""