#!/usr/bin/env python3
"""
Setup script for Bifrost
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read version from bifrost/__init__.py
version = {}
with open("bifrost/__init__.py") as f:
    for line in f:
        if line.startswith("__version__"):
            exec(line, version)

# Read README for long description
readme_file = Path("README.md")
long_description = readme_file.read_text() if readme_file.exists() else ""

setup(
    name="bifrost",
    version=version.get("__version__", "0.1.0"),
    author="Accelerated Industries",
    description="Bidirectional notification system for Claude Code via Signal",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/AcceleratedIndustries/Bifrost",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        # No external dependencies - uses only stdlib and system tools
    ],
    scripts=[
        "bin/bifrost",
        "bin/bifrost-send",
        "bin/bifrost-listen",
    ],
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Topic :: Communications",
        "Topic :: Software Development :: Tools",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: POSIX :: Linux",
    ],
    keywords="claude-code signal notifications automation",
)
