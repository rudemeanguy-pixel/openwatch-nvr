from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mac_scripts_parse() -> None:
    for relative in ("scripts/install-arlo-mac.sh", "scripts/start-mac.sh", "scripts/common.sh", "scripts/start-linux.sh"):
        subprocess.check_call(["bash", "-n", str(ROOT / relative)])


def test_install_arlo_mac_script_is_catalina_safe() -> None:
    script = (ROOT / "scripts/install-arlo-mac.sh").read_text(encoding="utf-8")
    assert ".venv/bin/python" in script
    assert "OpenWatch virtualenv is missing" in script
    assert '--only-binary="$WHEEL_ONLY"' in script or "--only-binary=cryptography,curl_cffi,pycryptodome" in script
    assert "cryptography,curl_cffi,pycryptodome" in script
    assert "pyaarlo==0.8.0.27" in script
    assert "cryptography==48.0.1" in script
    assert "from pyaarlo import PyArlo" in script
    assert "Cameras → Arlo login" in script
    mode = (ROOT / "scripts/install-arlo-mac.sh").stat().st_mode
    assert mode & stat.S_IXUSR


def test_start_mac_supports_with_arlo_flag() -> None:
    script = (ROOT / "scripts/start-mac.sh").read_text(encoding="utf-8")
    assert "--with-arlo" in script
    assert "install-arlo-mac.sh" in script
    assert "OPENWATCH_INSTALL_ARLO=0" in script
    help_out = subprocess.check_output(["bash", str(ROOT / "scripts/start-mac.sh"), "--help"], text=True)
    assert "--with-arlo" in help_out


def test_linux_start_still_uses_common_arlo_install() -> None:
    linux = (ROOT / "scripts/start-linux.sh").read_text(encoding="utf-8")
    common = (ROOT / "scripts/common.sh").read_text(encoding="utf-8")
    arlo_reqs = (ROOT / "requirements-arlo.txt").read_text(encoding="utf-8")
    base_reqs = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "ensure_python" in linux
    assert "requirements-arlo.txt" in common
    assert "OPENWATCH_INSTALL_ARLO" in common
    assert "pyaarlo==0.8.0.27" in arlo_reqs
    assert "cryptography>=43.0.0" in base_reqs
    # Linux requirements stay unpinned above the existing floor.
    assert "cryptography==48.0.1" not in base_reqs


def test_install_arlo_mac_fails_without_venv(tmp_path, monkeypatch) -> None:
    # Run a copy so the real project .venv is never required or created.
    script_dir = tmp_path / "scripts"
    script_dir.mkdir()
    source = (ROOT / "scripts/install-arlo-mac.sh").read_text(encoding="utf-8")
    target = script_dir / "install-arlo-mac.sh"
    target.write_text(source, encoding="utf-8")
    target.chmod(target.stat().st_mode | stat.S_IEXEC)
    result = subprocess.run(["bash", str(target)], capture_output=True, text=True)
    assert result.returncode != 0
    combined = f"{result.stdout}\n{result.stderr}"
    assert "virtualenv is missing" in combined
    assert os.environ.get("ARLO_PASSWORD") is None
