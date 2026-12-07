import subprocess
import sys
from uuid import uuid4

from noise_filter.ui.single_instance import acquire


def test_single_instance_second_acquire_fails():
    name = f"Local\nf-test-{uuid4()}"
    assert acquire(name) is True
    code = f"from noise_filter.ui.single_instance import acquire; import sys; sys.exit(0 if acquire({name!r}) else 1)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 1


def test_free_name_acquires_in_other_process():
    name = f"Local\nf-test-{uuid4()}"
    code = f"from noise_filter.ui.single_instance import acquire; import sys; sys.exit(0 if acquire({name!r}) else 1)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
