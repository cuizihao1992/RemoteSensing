#!/usr/bin/env python3
"""
清理代码中的敏感信息脚本
将API密钥、数据库凭据等敏感信息替换为占位符
"""

import os
import re
import glob

def cleanup_file(file_path):
    """清理单个文件中的敏感信息"""
    print(f"清理文件: {file_path}")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 替换百度云API密钥
    content = re.sub(
        r'access_key_id\s*=\s*[\'"][^\'"]+[\'"]',
        'access_key_id=\'YOUR_ACCESS_KEY_ID\'',
        content
    )
    content = re.sub(
        r'secret_access_key\s*=\s*[\'"][^\'"]+[\'"]',
        'secret_access_key=\'YOUR_SECRET_ACCESS_KEY\'',
        content
    )
    
    # 替换数据库凭据
    content = re.sub(
        r'db_host\s*=\s*[\'"][^\'"]+[\'"]',
        'db_host=\'YOUR_DB_HOST\'',
        content
    )
    content = re.sub(
        r'db_user\s*=\s*[\'"][^\'"]+[\'"]',
        'db_user=\'YOUR_DB_USER\'',
        content
    )
    content = re.sub(
        r'db_password\s*=\s*[\'"][^\'"]+[\'"]',
        'db_password=\'YOUR_DB_PASSWORD\'',
        content
    )
    content = re.sub(
        r'db_name\s*=\s*[\'"][^\'"]+[\'"]',
        'db_name=\'YOUR_DB_NAME\'',
        content
    )
    
    # 替换YAML文件中的敏感信息
    if file_path.endswith('.yaml') or file_path.endswith('.yml'):
        content = re.sub(
            r'access_key_id:\s*[\'"][^\'"]+[\'"]',
            'access_key_id: "YOUR_ACCESS_KEY_ID"',
            content
        )
        content = re.sub(
            r'secret_access_key:\s*[\'"][^\'"]+[\'"]',
            'secret_access_key: "YOUR_SECRET_ACCESS_KEY"',
            content
        )
        content = re.sub(
            r'db_host:\s*[\'"][^\'"]+[\'"]',
            'db_host: "YOUR_DB_HOST"',
            content
        )
        content = re.sub(
            r'db_user:\s*[\'"][^\'"]+[\'"]',
            'db_user: "YOUR_DB_USER"',
            content
        )
        content = re.sub(
            r'db_password:\s*[\'"][^\'"]+[\'"]',
            'db_password: "YOUR_DB_PASSWORD"',
            content
        )
        content = re.sub(
            r'db_name:\s*[\'"][^\'"]+[\'"]',
            'db_name: "YOUR_DB_NAME"',
            content
        )
    
    # 写回文件
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"✓ 已清理: {file_path}")

def main():
    """主函数"""
    print("开始清理代码中的敏感信息...")
    
    # 需要清理的文件类型
    file_patterns = [
        '**/*.py',
        '**/*.yaml',
        '**/*.yml',
        '**/*.cfg'
    ]
    
    # 排除的目录
    exclude_dirs = {
        '.git', '.venv', '__pycache__', 'cache', 'log', 'backup_*'
    }
    
    cleaned_files = []
    
    for pattern in file_patterns:
        for file_path in glob.glob(pattern, recursive=True):
            # 检查是否在排除目录中
            if any(exclude_dir in file_path for exclude_dir in exclude_dirs):
                continue
            
            if os.path.isfile(file_path):
                try:
                    cleanup_file(file_path)
                    cleaned_files.append(file_path)
                except Exception as e:
                    print(f"✗ 清理失败 {file_path}: {e}")
    
    print(f"\n清理完成！共清理了 {len(cleaned_files)} 个文件")
    print("\n请检查清理结果，然后重新提交代码")

if __name__ == '__main__':
    main()
