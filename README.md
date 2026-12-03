# 航迹哨兵

多无人机进港预警与锚地巡检项目的团队协作仓库。首版围绕双船交会与遮挡、航次核验、分船巡检、图像判读和回传开展仿真与台架验证。

## 开始协作

- 第一次参与项目，按 [GitHub 与 VS Code 提交教程（PDF）](docs/collaboration/PR_GUIDE.pdf) 完成一次提交。仓库所有者可以在教程末尾查看邀请步骤。
- 在 [Issues](https://github.com/Nobita-H/harbor-sentinel/issues) 查看当前任务、交付位置和验收标准。
- 每项任务从最新的 `main` 创建分支，提交后发起 Pull Request，由负责人审核合并。
- 在 [交付索引](docs/deliverables/README.md) 查找已经合入的成果和可访问的素材链接。

## 仓库目录

| 目录 | 内容 |
| --- | --- |
| [`src/ship_tracking/`](src/ship_tracking/) | 整船检测与航迹跟踪程序、运行依赖 |
| [`sim/ship_tracking/`](sim/ship_tracking/) | [场景复现说明](sim/ship_tracking/README.md)、共用航线和素材下载脚本 |
| [`sim/ship_tracking/blender/`](sim/ship_tracking/blender/) | 单船迎面航拍、双船交会场景与渲染 |
| [`sim/ship_tracking/gazebo/`](sim/ship_tracking/gazebo/) | Gazebo 场景生成、航线和相机插件 |
| [`tests/`](tests/) | 验收 CSV 核对、船尾泡沫回归测试 |
| [`docs/deliverables/`](docs/deliverables/) | 交付索引、验收记录、截图和逐帧数据 |
| [`docs/collaboration/`](docs/collaboration/) | 团队协作教程与配图 |

本地生成的工程、视频和跟踪结果放在 `outputs/`，Git 会忽略该目录。大型素材通过仓库交付附件或团队共享盘分发，在交付索引或对应 Issue 中记录链接、来源与版本。展示材料注明「仿真」「台架实拍」或「公开实景离线回放」。

## 快速验收

在仓库根目录运行以下命令，使用 Python 标准库核对三组场景的逐帧记录。

```bash
python3 -m unittest discover -s tests -p 'test_ship_tracking_delivery.py' -v
```

安装 NumPy 后，可运行 `python3 -m unittest discover -s tests -v` 一并检查船尾泡沫。
