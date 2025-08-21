#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速Python项目初始化脚本
类似 npm init -y
"""

import os
import subprocess
import sys

def run_command(command):
    """运行命令"""
    try:
        subprocess.run(command, shell=True, check=True)
        return True
    except subprocess.CalledProcessError:
        return False

def quick_init():
    """快速初始化项目"""
    print("🚀 快速Python项目初始化")
    print("=" * 40)
    
    # 1. 创建虚拟环境
    print("📦 创建虚拟环境...")
    if run_command("python -m venv .venv"):
        print("✅ 虚拟环境创建成功")
    else:
        print("❌ 虚拟环境创建失败")
        return
    
    # 2. 创建基础文件
    print("📄 创建基础文件...")
    
    # requirements.txt
    with open("requirements.txt", "w", encoding="utf-8") as f:
        f.write("""# 基础依赖
requests>=2.31.0
numpy>=1.24.0
pandas>=2.0.0

# 开发依赖
pytest>=7.0.0
black>=23.0.0
""")
    
    # .gitignore
    with open(".gitignore", "w", encoding="utf-8") as f:
        f.write("""# Python
__pycache__/
*.py[cod]
*.so
.Python
build/
dist/
*.egg-info/

# Virtual Environment
.venv/
venv/

# IDE
.vscode/
.idea/

# OS
.DS_Store
Thumbs.db

# Logs
*.log
""")
    
    # README.md
    with open("README.md", "w", encoding="utf-8") as f:
        f.write("""# Python项目

## 安装

```bash
# 激活虚拟环境
.venv\\Scripts\\Activate.ps1  # Windows
source .venv/bin/activate     # Linux/Mac

# 安装依赖
pip install -r requirements.txt
```

## 使用方法

```bash
python main.py
```
""")
    
    # main.py
    with open("main.py", "w", encoding="utf-8") as f:
        f.write("""#!/usr/bin/env python
# -*- coding: utf-8 -*-

def main():
    print("Hello, Python!")

if __name__ == "__main__":
    main()
""")
    
    print("✅ 基础文件创建成功")
    
    # 3. 安装基础依赖
    print("📦 安装基础依赖...")
    if os.name == "nt":  # Windows
        pip_path = ".venv\\Scripts\\pip.exe"
    else:  # Linux/Mac
        pip_path = ".venv/bin/pip"
    
    if run_command(f"{pip_path} install -r requirements.txt"):
        print("✅ 依赖安装成功")
    else:
        print("⚠️  依赖安装失败，请手动安装")
    
    print("\n" + "=" * 40)
    print("🎉 项目初始化完成！")
    print("\n📝 下一步:")
    print("1. 激活虚拟环境:")
    if os.name == "nt":
        print("   .venv\\Scripts\\Activate.ps1")
    else:
        print("   source .venv/bin/activate")
    print("2. 运行项目:")
    print("   python main.py")

if __name__ == "__main__":
    quick_init() 