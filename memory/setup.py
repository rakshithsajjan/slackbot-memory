"""
Setup configuration for the Memory System package.
"""

from setuptools import setup, find_packages

with open("requirements.txt") as f:
    requirements = f.read().splitlines()

with open("README.md") as f:
    long_description = f.read()

setup(
    name="memory-system",
    version="2.0.0",
    author="Your Name",
    author_email="your.email@example.com",
    description="A comprehensive multi-layered memory system for storing and retrieving digital life experiences",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/memory-system",
    packages=find_packages(exclude=["tests*", "docs"]),
    install_requires=requirements,
    python_requires=">=3.8",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    entry_points={
        "console_scripts": [
            "memory-process=cli.process_video:main",
            "memory-query=cli.query:main",
        ],
    },
)

