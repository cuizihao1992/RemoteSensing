#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
安全的批量删除脚本
包含预览、确认和备份功能
"""

import os
import shutil
import glob
from pathlib import Path
from datetime import datetime

class SafeCleanup:
    def __init__(self, backup_dir="backup"):
        self.backup_dir = backup_dir
        self.deleted_files = []
        
    def preview_files(self, pattern, recursive=True):
        """预览要删除的文件"""
        print(f"🔍 预览匹配模式 '{pattern}' 的文件:")
        print("=" * 50)
        
        files = []
        if recursive:
            # 递归搜索
            for root, dirs, filenames in os.walk('.'):
                for filename in filenames:
                    if glob.fnmatch.fnmatch(filename, pattern):
                        filepath = os.path.join(root, filename)
                        files.append(filepath)
        else:
            # 当前目录搜索
            files = glob.glob(pattern)
        
        if not files:
            print("❌ 没有找到匹配的文件")
            return []
        
        print(f"📁 找到 {len(files)} 个文件:")
        for i, filepath in enumerate(files[:20], 1):  # 只显示前20个
            print(f"  {i:2d}. {filepath}")
        
        if len(files) > 20:
            print(f"  ... 还有 {len(files) - 20} 个文件")
        
        return files
    
    def backup_files(self, files):
        """备份文件"""
        if not files:
            return
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{self.backup_dir}_{timestamp}"
        
        print(f"💾 备份文件到: {backup_path}")
        
        try:
            os.makedirs(backup_path, exist_ok=True)
            
            for filepath in files:
                if os.path.exists(filepath):
                    # 创建备份目录结构
                    backup_file = os.path.join(backup_path, filepath)
                    backup_dir = os.path.dirname(backup_file)
                    os.makedirs(backup_dir, exist_ok=True)
                    
                    # 复制文件
                    shutil.copy2(filepath, backup_file)
                    
            print(f"✅ 备份完成: {len(files)} 个文件")
            return backup_path
        except Exception as e:
            print(f"❌ 备份失败: {e}")
            return None
    
    def delete_files(self, files, backup=True, confirm=True):
        """删除文件"""
        if not files:
            print("❌ 没有文件需要删除")
            return False
        
        print(f"🗑️  准备删除 {len(files)} 个文件")
        
        # 备份
        if backup:
            backup_path = self.backup_files(files)
            if not backup_path:
                print("❌ 备份失败，取消删除")
                return False
        
        # 确认删除
        if confirm:
            response = input(f"\n⚠️  确认删除 {len(files)} 个文件吗？(y/N): ")
            if response.lower() != 'y':
                print("❌ 取消删除")
                return False
        
        # 执行删除
        deleted_count = 0
        for filepath in files:
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                    deleted_count += 1
                    self.deleted_files.append(filepath)
            except Exception as e:
                print(f"❌ 删除失败 {filepath}: {e}")
        
        print(f"✅ 删除完成: {deleted_count}/{len(files)} 个文件")
        return True
    
    def cleanup_python_cache(self, confirm=True):
        """清理Python缓存文件"""
        patterns = [
            "__pycache__",
            "*.pyc",
            "*.pyo",
            "*.pyd"
        ]
        
        all_files = []
        for pattern in patterns:
            files = self.preview_files(pattern, recursive=True)
            all_files.extend(files)
        
        if all_files:
            return self.delete_files(all_files, backup=True, confirm=confirm)
        return False
    
    def cleanup_macos_files(self, confirm=True):
        """清理macOS相关文件"""
        patterns = [
            "._*",
            ".DS_Store",
            ".DS_Store?",
            ".AppleDouble",
            ".LSOverride"
        ]
        
        all_files = []
        for pattern in patterns:
            files = self.preview_files(pattern, recursive=True)
            all_files.extend(files)
        
        if all_files:
            return self.delete_files(all_files, backup=True, confirm=confirm)
        return False
    
    def cleanup_logs(self, confirm=True):
        """清理日志文件"""
        patterns = [
            "*.log",
            "logs/*",
            "log/*"
        ]
        
        all_files = []
        for pattern in patterns:
            files = self.preview_files(pattern, recursive=True)
            all_files.extend(files)
        
        if all_files:
            return self.delete_files(all_files, backup=True, confirm=confirm)
        return False

def main():
    """主函数"""
    print("🧹 安全批量删除工具")
    print("=" * 50)
    
    cleanup = SafeCleanup()
    
    while True:
        print("\n选择操作:")
        print("1. 清理Python缓存文件")
        print("2. 清理macOS相关文件")
        print("3. 清理日志文件")
        print("4. 自定义模式删除")
        print("5. 查看删除历史")
        print("0. 退出")
        
        choice = input("\n请输入选择 (0-5): ").strip()
        
        if choice == '0':
            print("👋 退出程序")
            break
        elif choice == '1':
            cleanup.cleanup_python_cache()
        elif choice == '2':
            cleanup.cleanup_macos_files()
        elif choice == '3':
            cleanup.cleanup_logs()
        elif choice == '4':
            pattern = input("请输入文件模式 (如: *.tmp): ").strip()
            if pattern:
                files = cleanup.preview_files(pattern, recursive=True)
                if files:
                    cleanup.delete_files(files)
        elif choice == '5':
            if cleanup.deleted_files:
                print("📋 删除历史:")
                for i, filepath in enumerate(cleanup.deleted_files, 1):
                    print(f"  {i}. {filepath}")
            else:
                print("📋 暂无删除历史")
        else:
            print("❌ 无效选择")

if __name__ == "__main__":
    main() 