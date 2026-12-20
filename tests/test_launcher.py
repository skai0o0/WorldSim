"""Regression checks for the Windows batch launcher and key-free status output."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAT = ROOT / "worldsim.bat"


def test_launcher_help_renders_clean_vietnamese():
    proc = subprocess.run(
        ["cmd.exe", "/c", str(BAT), "help"],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
        timeout=20,
    )
    assert proc.returncode == 0, proc.stderr
    output = proc.stdout
    for word in ("Cập nhật", "Khởi động", "kiểm tra", "update", "quick", "sync", "status", "stop-all"):
        assert word in output
    assert "Ã" not in output


def test_launcher_status_never_leaks_api_key():
    sentinel = "top-secret-launcher-key-999"
    env = {**os.environ, "WORLDSIM_INFERENCE_API_KEY": sentinel}
    proc = subprocess.run(
        ["cmd.exe", "/c", str(BAT), "status"],
        check=False,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    combined = proc.stdout + proc.stderr
    assert sentinel not in combined
    assert "Đã cấu hình" in proc.stdout
    assert "Định tuyến" in proc.stdout
    assert "Ã" not in proc.stdout
