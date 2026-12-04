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
| [`tests/`](tests/) | 核对验收 CSV、船尾泡沫和交付包更新规则 |
| [`docs/deliverables/`](docs/deliverables/) | 交付索引、验收记录、截图和逐帧数据 |
| [`docs/collaboration/`](docs/collaboration/) | 团队协作教程与配图 |

## 本地文件放在哪里

| 要找的文件 | 固定位置 |
| --- | --- |
| 发给队友的 ZIP | `outputs/交付/YYYY-MM-DD/`，按实际打包日期分目录 |
| 当前工程、原片、回放和轨迹 | `outputs/ship-tracking/` 下的 `blender-reference/`、`blender-aerial/`、`gazebo/` |
| 临时渲染、解压和复查 | `outputs/tmp/`，核对后清理 |
| 协作教程 | [PDF](docs/collaboration/PR_GUIDE.pdf)、[截图](docs/collaboration/screenshots/)和[生成脚本](docs/collaboration/source/) |

交付包统一命名为 `姓名-任务-用途.zip`。每类只留最近一次验证通过的包。只更新文案时，美工、源码和验收包仍保留在各自的打包日期下。具体规则见[文件管理约定](AGENTS.md)。

在 `outputs/` 下，Git 只同步[打包脚本和配套文字](outputs/ship-tracking/打包/)。需要视频、工程或 ZIP 的同学，从[交付索引](docs/deliverables/README.md)或对应 Issue 找附件。展示材料注明「仿真」「台架实拍」或「公开实景离线回放」。

## 打包整船跟踪成果

武子恒交付时用下面的命令。只取现成材料的同学可以跳过。

先把最新验收包里的三个场景目录放到 `outputs/ship-tracking/`，与 `打包/` 并列。若使用早期附件，原目录名可能带日期，且缺少文案用的 `blender-reference/raw-0096.png`，可从文案包的 `单船仿真/` 取出。打源码包还需将官方权重放在 `~/.cache/harbor-sentinel/weights/yolo11s.pt`，下载方法见[复现说明](sim/ship_tracking/README.md)。

核对素材和[分工说明](outputs/ship-tracking/打包/按分工发送.txt)后，在项目根目录运行对应命令。脚本按北京时间归档，每个包校验通过后才清理旧日期下的同名包。

| 需要更新 | 命令 |
| --- | --- |
| PPT 图片和视频 | `python3 outputs/ship-tracking/打包/pack.py 美工素材` |
| 计划书文字、轨迹与失败案例 | `python3 outputs/ship-tracking/打包/pack.py 文案素材` |
| 检测与仿真代码、权重、运行样例 | `python3 outputs/ship-tracking/打包/pack.py 源码和模型权重` |
| 可编辑工程、原片、回放和验收记录 | `python3 outputs/ship-tracking/打包/pack.py 验收材料` |

四类都要更新时，运行 `python3 outputs/ship-tracking/打包/pack.py 全部`。

## 快速验收

在仓库根目录运行以下命令，使用 Python 标准库核对三组场景的逐帧记录。

```bash
python3 -m unittest discover -s tests -p 'test_ship_tracking_delivery.py' -v
```

安装 NumPy 后，可运行 `python3 -m unittest discover -s tests -v` 一并检查船尾泡沫和交付包更新规则。
