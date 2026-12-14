"""Build the AWS Lambda Python 3.13 ARM64 deployment directory in backend/.lambda-build/."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

# Packages already provided by the AWS Lambda Python 3.13 base runtime.
LAMBDA_PROVIDED_PACKAGES = frozenset(
    {
        "boto3",
        "botocore",
        "s3transfer",
        "jmespath",
        "python-dateutil",
        "six",
        "urllib3",
    }
)


def _normalize_package_name(requirement_line: str) -> str:
    raw_name = re.split(r"[=<>!~;\s\[]", requirement_line, maxsplit=1)[0]
    return re.sub(r"[-_.]+", "-", raw_name).strip().lower()


def _export_filtered_requirements(backend_dir: Path) -> list[str]:
    result = subprocess.run(
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-editable",
            "--no-hashes",
            "--no-emit-project",
        ],
        cwd=backend_dir,
        check=True,
        capture_output=True,
        text=True,
    )
    filtered: list[str] = []
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        pkg_name = _normalize_package_name(stripped)
        if pkg_name in LAMBDA_PROVIDED_PACKAGES:
            continue
        filtered.append(stripped)
    return filtered


def build_lambda_bundle(backend_dir: Path | None = None) -> Path:
    """Export runtime dependencies for ARM64 Linux and bundle backend/src + config."""
    resolved_backend = (backend_dir or Path(__file__).resolve().parents[1]).resolve()
    build_dir = resolved_backend / ".lambda-build"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)

    requirements = _export_filtered_requirements(resolved_backend)
    with tempfile.TemporaryDirectory() as tmp_dir:
        req_path = Path(tmp_dir) / "lambda-requirements.txt"
        req_path.write_text("\n".join(requirements) + "\n", encoding="utf-8")
        if requirements:
            subprocess.run(
                [
                    "uv",
                    "pip",
                    "install",
                    "--no-deps",
                    "--target",
                    str(build_dir),
                    "--python-version",
                    "3.13",
                    "--python-platform",
                    "aarch64-unknown-linux-gnu",
                    "--only-binary=:all:",
                    "-r",
                    str(req_path),
                ],
                cwd=resolved_backend,
                check=True,
            )

    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", "*.pyd")
    shutil.copytree(
        resolved_backend / "src" / "portfolio_api",
        build_dir / "portfolio_api",
        ignore=ignore,
    )
    shutil.copytree(resolved_backend / "config", build_dir / "config", ignore=ignore)

    files = [p for p in build_dir.rglob("*") if p.is_file()]
    total_mb = sum(p.stat().st_size for p in files) / (1024 * 1024)
    print(f"Built Lambda ARM64 bundle in {build_dir} ({len(files)} files, {total_mb:.2f} MB)")
    return build_dir


if __name__ == "__main__":
    build_lambda_bundle()
