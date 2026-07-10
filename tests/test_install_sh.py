from __future__ import annotations

import os
import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO_ROOT / "install.sh"


def _write_ssh_stub(tmp_path: Path, stdout_text: str, exit_code: int) -> Path:
    ssh_stub = tmp_path / "ssh"
    ssh_stub.write_text(
        "#!/usr/bin/env bash\n"
        f"printf '%s\\n' {stdout_text!r}\n"
        f"exit {exit_code}\n"
    )
    ssh_stub.chmod(0o755)
    return ssh_stub


def _run_github_ssh_access_ok(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PATH"] = f"{tmp_path}:{env['PATH']}"
    return subprocess.run(
        [
            "bash",
            "-c",
            f'set -euo pipefail; source "{INSTALL_SH}"; github_ssh_access_ok',
        ],
        cwd=REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
    )


def test_github_ssh_access_ok_accepts_github_success_message_with_exit_1(tmp_path: Path) -> None:
    _write_ssh_stub(
        tmp_path,
        "Hi benkutil! You've successfully authenticated, but GitHub does not provide shell access.",
        1,
    )

    result = _run_github_ssh_access_ok(tmp_path)

    assert result.returncode == 0, result.stderr


def test_github_ssh_access_ok_rejects_non_authenticated_output(tmp_path: Path) -> None:
    _write_ssh_stub(
        tmp_path,
        "git@github.com: Permission denied (publickey).",
        255,
    )

    result = _run_github_ssh_access_ok(tmp_path)

    assert result.returncode != 0
