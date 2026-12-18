#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包发布产物到 dist/：CLI、网页版单文件、源码 zip。"""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
VERSION = sys.argv[1] if len(sys.argv) > 1 else 'v1.0.0'

SRC_FILES = [
    'facex.py', 'facex-core.js', '_web_template.html', 'build.py', 'serve.py',
    'test_facex.py', 'test/test-core.mjs',
    'README.md', 'README_EN.md', 'CHANGELOG.md', 'CONTRIBUTING.md', 'LICENSE',
    'requirements.txt', '.gitignore', 'docs/format.md', 'docs/faq.md',
]
SKIP_NAMES = {'__pycache__', '.git', 'dist', '.github'}


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    # 1. 重建网页版
    subprocess.run([sys.executable, os.path.join(HERE, 'build.py')], check=True)
    os.makedirs(DIST, exist_ok=True)

    # 2. 网页版单文件（改名带版本号，方便直接挂 release 资产）
    web = os.path.join(HERE, 'facex-web.html')
    web_out = os.path.join(DIST, 'facex-web-%s.html' % VERSION)
    shutil.copyfile(web, web_out)

    # 3. CLI 单文件（Python 脚本本身就够，直接复制）
    cli_out = os.path.join(DIST, 'facex.py')
    shutil.copyfile(os.path.join(HERE, 'facex.py'), cli_out)

    # 4. 全量源码包
    src_out = os.path.join(DIST, 'facex-%s-src.zip' % VERSION)
    with zipfile.ZipFile(src_out, 'w', zipfile.ZIP_DEFLATED) as zf:
        for rel in SRC_FILES:
            full = os.path.join(HERE, rel)
            if os.path.exists(full):
                zf.write(full, 'facex/' + rel.replace(os.sep, '/'))

    # 5. 校验和
    sums = []
    for name in sorted(os.listdir(DIST)):
        p = os.path.join(DIST, name)
        if os.path.isfile(p) and name != 'SHA256SUMS.txt':
            sums.append('%s  %s' % (sha256(p), name))
    with open(os.path.join(DIST, 'SHA256SUMS.txt'), 'w') as f:
        f.write('\n'.join(sums) + '\n')

    print('发布产物 ->', DIST)
    for line in sums:
        print('  ' + line)


if __name__ == '__main__':
    main()
