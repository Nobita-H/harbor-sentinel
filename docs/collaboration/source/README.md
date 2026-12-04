# 更新协作教程

直接阅读[现有 PDF](../PR_GUIDE.pdf)即可学习提交流程。维护教程时，在仓库根目录运行下面的命令，会覆盖这份 PDF。

```bash
python3 -m pip install reportlab Pillow
python3 docs/collaboration/source/guide.py
```

脚本通过 Fontconfig 的 `fc-match` 查找黑体（SimHei）、Times New Roman 和 DejaVu Sans Mono。更新前确认本机已安装对应字体。

正文和截图标注在 `guide.py`，排版在 `layout.py`。换图时使用[截图目录](../screenshots/)中的文件名，核对红框位置、分页和链接后再提交。
