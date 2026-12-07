import subprocess
import sys
from uuid import uuid4

from noise_filter.ui.single_instance import acquire


def test_single_instance_second_acquire_fails():
    name = f"Local\\nf-test-{uuid4()}"
    assert acquire(name) is True
    code = f"from noise_filter.ui.single_instance import acquire; import sys; sys.exit(0 if acquire({name!r}) else 1)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 1


def test_free_name_acquires_in_other_process():
    name = f"Local\\nf-test-{uuid4()}"
    code = f"from noise_filter.ui.single_instance import acquire; import sys; sys.exit(0 if acquire({name!r}) else 1)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_second_instance_asks_first_to_show_window():
    from noise_filter.ui.single_instance import create_show_event, show_requested
    name = f"Local\\nf-show-{uuid4()}"
    ev = create_show_event(name)
    assert show_requested(ev) is False
    code = f"from noise_filter.ui.single_instance import signal_show; signal_show({name!r})"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
    assert show_requested(ev) is True
    assert show_requested(ev) is False          # one request, one show


def test_signal_without_running_app_does_nothing():
    from noise_filter.ui.single_instance import signal_show
    signal_show(f"Local\\nf-show-{uuid4()}")    # must not raise


def test_show_requested_tolerates_missing_event():
    from noise_filter.ui.single_instance import show_requested
    assert show_requested(None) is False
