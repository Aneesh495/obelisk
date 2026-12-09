from pathlib import Path

from setuptools import setup, find_packages

setup(
    name="obelisk-db",
    version="1.0.0",
    description="Python client driver for the Obelisk transactional database engine",
    author="Aneesh",
    long_description=Path(__file__).with_name("README.md").read_text(encoding="utf-8"),
    long_description_content_type="text/markdown",
    license="MIT",
    license_files=["LICENSE"],
    packages=find_packages(),
    python_requires=">=3.8",
    classifiers=[
        "Programming Language :: Python :: 3",
        "Topic :: Database :: Database Engines/Servers",
    ],
)
