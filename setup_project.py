#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Python项目初始化脚本
类似 npm init 的功能
"""

import os
import sys
import subprocess
import json
from pathlib import Path

def run_command(command, cwd=None):
    """运行命令"""
    try:
        result = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True)
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def create_virtual_environment(project_name):
    """创建虚拟环境"""
    print(f"🔧 创建虚拟环境: {project_name}")
    
    # 创建虚拟环境
    success, stdout, stderr = run_command(f"python -m venv .venv")
    if success:
        print("✅ 虚拟环境创建成功")
    else:
        print(f"❌ 虚拟环境创建失败: {stderr}")
        return False
    
    return True

def create_project_structure():
    """创建项目结构"""
    print("📁 创建项目结构...")
    
    # 创建目录
    directories = [
        "src",
        "tests",
        "docs",
        "data",
        "logs",
        "config"
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"  📂 创建目录: {directory}")
    
    # 创建基础文件
    files = {
        "README.md": """# 项目名称

## 项目描述

## 安装

```bash
# 创建虚拟环境
python -m venv .venv

# 激活虚拟环境
# Windows
.venv\\Scripts\\Activate.ps1
# Linux/Mac
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

## 使用方法

## 贡献

## 许可证
""",
        "requirements.txt": """# 基础依赖
requests>=2.31.0
numpy>=1.24.0
pandas>=2.0.0

# 开发依赖
pytest>=7.0.0
black>=23.0.0
flake8>=6.0.0
""",
        "requirements-dev.txt": """# 开发依赖
-r requirements.txt

# 测试工具
pytest>=7.0.0
pytest-cov>=4.0.0
pytest-mock>=3.10.0

# 代码质量
black>=23.0.0
flake8>=6.0.0
mypy>=1.0.0
isort>=5.12.0

# 文档
sphinx>=7.0.0
sphinx-rtd-theme>=1.3.0
""",
        ".gitignore": """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual Environment
.venv/
venv/
ENV/

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# Logs
*.log
logs/

# Data
data/
*.csv
*.json
*.xlsx

# Environment variables
.env
.env.local
""",
        "setup.py": """#!/usr/bin/env python
# -*- coding: utf-8 -*-

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="project-name",
    version="0.1.0",
    author="Your Name",
    author_email="your.email@example.com",
    description="A short description of your project",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/username/project-name",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    python_requires=">=3.9",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
        ],
    },
)
""",
        "pyproject.toml": """[build-system]
requires = ["setuptools>=45", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "project-name"
version = "0.1.0"
description = "A short description of your project"
readme = "README.md"
requires-python = ">=3.9"
license = {text = "MIT"}
authors = [
    {name = "Your Name", email = "your.email@example.com"},
]
keywords = ["python", "project"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Operating System :: OS Independent",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.9",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "black>=23.0.0",
    "flake8>=6.0.0",
]

[tool.black]
line-length = 88
target-version = ['py39']
include = '\\.pyi?$'
extend-exclude = '''
/(
  # directories
  \\.eggs
  | \\.git
  | \\.hg
  | \\.mypy_cache
  | \\.tox
  | \\.venv
  | build
  | dist
)/
'''

[tool.isort]
profile = "black"
multi_line_output = 3
line_length = 88

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = [
    "--strict-markers",
    "--strict-config",
    "--verbose",
    "--tb=short",
]
markers = [
    "slow: marks tests as slow (deselect with '-m \"not slow\"')",
    "integration: marks tests as integration tests",
]
""",
        "src/__init__.py": """# -*- coding: utf-8 -*-
\"\"\"
项目主模块
\"\"\"

__version__ = "0.1.0"
__author__ = "Your Name"
__email__ = "your.email@example.com"
""",
        "tests/__init__.py": """# -*- coding: utf-8 -*-
\"\"\"
测试模块
\"\"\"
""",
        "tests/test_example.py": """# -*- coding: utf-8 -*-
\"\"\"
示例测试
\"\"\"

import pytest


def test_example():
    \"\"\"示例测试函数\"\"\"
    assert True


def test_math():
    \"\"\"数学运算测试\"\"\"
    assert 2 + 2 == 4
    assert 3 * 4 == 12


@pytest.mark.slow
def test_slow_operation():
    \"\"\"慢速操作测试\"\"\"
    # 这里可以放置需要较长时间的测试
    assert True
""",
        "config/config.yaml": """# 配置文件
app:
  name: "My Application"
  version: "0.1.0"
  debug: true

database:
  host: "localhost"
  port: 5432
  name: "mydb"
  user: "user"
  password: "password"

logging:
  level: "INFO"
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  file: "logs/app.log"
""",
        "main.py": """#!/usr/bin/env python
# -*- coding: utf-8 -*-
\"\"\"
主程序入口
\"\"\"

import sys
import os

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from src import __version__


def main():
    \"\"\"主函数\"\"\"
    print(f"🚀 应用程序启动 - 版本 {__version__}")
    print("📝 在这里添加你的主程序逻辑")
    
    # 示例：读取配置文件
    try:
        import yaml
        with open("config/config.yaml", "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        print(f"📋 应用名称: {config['app']['name']}")
    except ImportError:
        print("⚠️  PyYAML未安装，跳过配置文件读取")
    except FileNotFoundError:
        print("⚠️  配置文件未找到")


if __name__ == "__main__":
    main()
"""
    }
    
    for filename, content in files.items():
        with open(filename, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  📄 创建文件: {filename}")

def install_dependencies():
    """安装基础依赖"""
    print("📦 安装基础依赖...")
    
    # 激活虚拟环境并安装依赖
    if os.name == "nt":  # Windows
        activate_script = ".venv\\Scripts\\Activate.ps1"
        pip_path = ".venv\\Scripts\\pip.exe"
    else:  # Linux/Mac
        activate_script = ".venv/bin/activate"
        pip_path = ".venv/bin/pip"
    
    # 安装基础依赖
    success, stdout, stderr = run_command(f"{pip_path} install -r requirements.txt")
    if success:
        print("✅ 基础依赖安装成功")
    else:
        print(f"❌ 基础依赖安装失败: {stderr}")
    
    # 安装开发依赖
    success, stdout, stderr = run_command(f"{pip_path} install -r requirements-dev.txt")
    if success:
        print("✅ 开发依赖安装成功")
    else:
        print(f"❌ 开发依赖安装失败: {stderr}")

def create_activation_script():
    """创建激活脚本"""
    print("🔧 创建激活脚本...")
    
    if os.name == "nt":  # Windows
        script_content = """@echo off
echo 正在激活虚拟环境...
call .venv\\Scripts\\activate.bat
echo 虚拟环境已激活！
echo 使用 'deactivate' 退出虚拟环境
cmd /k
"""
        with open("activate.bat", "w", encoding="utf-8") as f:
            f.write(script_content)
        print("  📄 创建文件: activate.bat")
    else:  # Linux/Mac
        script_content = """#!/bin/bash
echo "正在激活虚拟环境..."
source .venv/bin/activate
echo "虚拟环境已激活！"
echo "使用 'deactivate' 退出虚拟环境"
exec $SHELL
"""
        with open("activate.sh", "w", encoding="utf-8") as f:
            f.write(script_content)
        os.chmod("activate.sh", 0o755)
        print("  📄 创建文件: activate.sh")

def main():
    """主函数"""
    print("🚀 Python项目初始化工具")
    print("=" * 50)
    
    # 获取项目名称
    project_name = input("请输入项目名称 (默认: my-project): ").strip()
    if not project_name:
        project_name = "my-project"
    
    print(f"\n📋 项目信息:")
    print(f"  项目名称: {project_name}")
    print(f"  当前目录: {os.getcwd()}")
    
    # 确认创建
    confirm = input("\n是否继续创建项目? (y/N): ").strip().lower()
    if confirm not in ['y', 'yes']:
        print("❌ 项目创建已取消")
        return
    
    print("\n" + "=" * 50)
    
    # 创建虚拟环境
    if not create_virtual_environment(project_name):
        return
    
    # 创建项目结构
    create_project_structure()
    
    # 安装依赖
    install_dependencies()
    
    # 创建激活脚本
    create_activation_script()
    
    print("\n" + "=" * 50)
    print("🎉 项目创建完成！")
    print("\n📝 下一步操作:")
    print("1. 激活虚拟环境:")
    if os.name == "nt":
        print("   .venv\\Scripts\\Activate.ps1")
        print("   或者双击 activate.bat")
    else:
        print("   source .venv/bin/activate")
        print("   或者运行 ./activate.sh")
    print("2. 运行项目:")
    print("   python main.py")
    print("3. 运行测试:")
    print("   pytest")
    print("4. 格式化代码:")
    print("   black .")
    print("\n📚 更多信息请查看 README.md")

if __name__ == "__main__":
    main() 