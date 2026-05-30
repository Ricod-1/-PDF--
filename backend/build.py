"""构建 FC 部署包"""
import os, shutil, subprocess, zipfile, sys
from pathlib import Path

DIST = Path("deploy_dist")
PKGS = [
    "fastapi==0.115.0",
    "uvicorn==0.30.6",
    "pydantic==2.9.2",
    "PyMuPDF==1.24.12",
    "python-multipart==0.0.12",
    "openai==1.51.0",
    "httpx==0.27.2",
    "python-dotenv==1.0.1",
]

PYTHON = sys.executable
WHEELS_DIR = DIST / "_wheels"
PYTHON_DIR = DIST

def step(msg): print(f"[{msg}]")

step("清理旧目录")
if DIST.exists(): shutil.rmtree(DIST)

step("复制源码")
shutil.copytree("src", DIST / "src")
shutil.copy("requirements.txt", DIST / "requirements.txt")

step("下载 Linux wheel 包（需几分钟）")
WHEELS_DIR.mkdir(parents=True)
subprocess.run([
    PYTHON, "-m", "pip", "download",
    "--python-version", "3.12",
    "--platform", "manylinux2014_x86_64",
    "--only-binary", ":all:",
    "-d", str(WHEELS_DIR),
    "-i", "https://pypi.tuna.tsinghua.edu.cn/simple/",
] + PKGS, check=True)

step("解压 wheel 到 python/ 目录")
PYTHON_DIR.mkdir(parents=True)
for whl in sorted(WHEELS_DIR.glob("*.whl")):
    print(f"  解压: {whl.name}")
    with zipfile.ZipFile(whl) as zf:
        for name in zf.namelist():
            # 只提取纯包目录（跳过 .data 目录）
            if "/" in name and not name.startswith(".data"):
                target = PYTHON_DIR / name
                if name.endswith("/"):
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(name) as src, open(target, "wb") as dst:
                        dst.write(src.read())

step("清理临时文件")
shutil.rmtree(WHEELS_DIR)

step("打包 deploy_package.zip")
shutil.make_archive("deploy_package", "zip", DIST)

import glob
size = os.path.getsize("deploy_package.zip")
print(f"\n✅ 完成！deploy_package.zip ({size/1024/1024:.1f} MB)")
print("方式1: 上传到 FC 控制台（代码标签 → 上传）")
print("方式2: 解压到 dist/ 后 s deploy")
