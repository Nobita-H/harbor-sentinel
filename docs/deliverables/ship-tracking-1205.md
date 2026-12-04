# 12 月 5 日整船检测与航迹跟踪验收记录

负责人为武子恒。各场景均为固定视角仿真。PPT 中请按来源标注“Blender 仿真”或“Gazebo 仿真”。本次验收覆盖整船检测、同视角编号和遮挡后的换号复查，跨视角交接尚待联调。

## 按分工取用

下表对应 GitHub 首版附件。新打的本地包按[打包说明](../../README.md#打包整船跟踪成果)分为美工、文案、源码和验收四类。新版验收包的场景目录固定为 `outputs/ship-tracking/`。需要源码和模型权重一起运行时，可向武子恒取源码包。

在[仓库交付附件](https://github.com/Nobita-H/harbor-sentinel/releases/tag/untagged-390d7ef51630ab93ce26)中选择一份压缩包即可。附件暂存在私有仓库的发布草稿中，需要仓库写入权限。若链接变更，可在 [Releases](https://github.com/Nobita-H/harbor-sentinel/releases) 中查找“12 月 5 日整船检测与航迹跟踪”。

| 使用人 | 下载 | 内容 |
| --- | --- | --- |
| 美工 | `art.zip` | 4K 无框图、检测截图、原片、船浪特写和带框回放，共五项。第 4 页可并排放前两图。 |
| 文案 | `writing.zip` | 阶段进展、结果汇总、原片对照、逐帧记录、失败例和来源。独立判读结果待补。 |
| 技术与验收 | `review.zip` | 两个 Blender 工程、三组场景的原片与回放、源码及验收记录。解压到独立目录后，从 `outputs/12-05-ship-tracking/` 查看下表。 |

只需查数据时，直接打开[仿真汇总](ship-tracking/blender-reference/仿真结果汇总.csv)、[单船轨迹](ship-tracking/blender-reference/tracks.csv)、[双船事件](ship-tracking/blender-aerial/failure-events.csv)或 [Gazebo 事件](ship-tracking/gazebo/failure-events.csv)。按[快速验收](../../README.md#快速验收)运行离线检查，可核对三组数据的逐帧计数、编号及关键帧记录。

## 先看检测与换号

![单船第 96 帧的整船检测框](ship-tracking/blender-reference/detection-96.jpg)

| 第 10 帧，拖轮编号 02 | 第 72 帧，拖轮部分可见但漏检 | 第 100 帧，拖轮编号 08 |
| --- | --- | --- |
| ![交会前](ship-tracking/blender-aerial/crossing-10.jpg) | ![交会遮挡](ship-tracking/blender-aerial/crossing-72.jpg) | ![分离后](ship-tracking/blender-aerial/crossing-100.jpg) |

以上四图均从 Blender 仿真带框回放抽帧。拖轮连续 28 帧没有轨迹，时长约 2.33 秒。统计漏检时还需逐帧核对可见性和候选框。

## 完整验收包目录

| 用途 | 相对目录 | 优先查看 |
| --- | --- | --- |
| 单船航拍展示 | `blender-reference/` | `reference-view.png`、`ppt-detection.png`、`approach_tracked.mp4` |
| 双船交会、漏检和换号复查 | `blender-aerial/` | `03_crossing_failure.mp4`、`failure-events.csv` |
| Gazebo 工程基线 | `gazebo/` | `01_demo_tracked.mp4`、`02_crossing_tracked.mp4` |

各目录的 `tracks.csv` 记录带编号的轨迹，`detections.csv` 记录候选框，`frame-timeline.csv` 每帧一行。按片段、相机和帧号对照原片与带框回放。帧号从 0 起算，坐标原点为画面左上角。编号只在当前片段和视角内有效。候选框未形成轨迹、可见船漏检、全遮挡分别记录。[复现步骤与素材来源](../../sim/ship_tracking/README.md)

## Gazebo 工程基线

Gazebo Classic 11.15.1 使用相机 CAM01 拍摄两段独立路线。每段为 960 × 540、12 帧/秒、192 帧。YOLO11s 检测 `boat` 类，输入尺寸参数为 960，检测阈值为 0.10，ByteTrack 启用轨迹的阈值为 0.25。

- `01_demo_raw.mp4` 中，两艘船在 192 帧均保持编号 1 和 2。
- `02_crossing_raw.mp4` 中，近船 A 的编号 1 持续 192 帧。远船 B 在第 0–41 帧为编号 2，第 68–72 帧的局部框为编号 6，第 148 帧起以编号 12 恢复。
- 核对交会原片第 41、53、72、92、117、148 帧后，第 53、117 帧记为可见船漏检，第 92 帧记为全遮挡。第 148 帧可见同一条远船换号。具体判读见 `gazebo/failure-events.csv`。
- `03_failure_raw.mp4` 和 `03_failure_tracked.mp4` 截取交会原片第 36–171 帧，约 11.3 秒。带框画面保留原片帧号。

## Blender 双船交会复查

`blender-aerial/` 中的 `harbor-crossing.blend` 包含支线集装箱船 A、港作拖轮 B 和交会动画。`02_crossing_raw.mp4` 与 `02_crossing_tracked.mp4` 各 144 帧，1920 × 1080，12 帧/秒。`03_crossing_failure.mp4` 截取第 39–111 帧，保留原片帧号。可按下表定位，再对照该目录的 `failure-events.csv` 逐帧复查。

| 原片帧号 | 拖轮 B 的观察结果 |
| --- | --- |
| 43 | 整船编号 2 与局部编号 6 同时出现，记为重复框。 |
| 59 | 船身部分遮挡，仍有编号 2。 |
| 60–87 | 未输出拖轮轨迹。第 62、85 帧有候选框。第 72 帧仍可见驾驶舱和部分船身，但检测器只检出集装箱船，记为可见船漏检。 |
| 88、100 | 同一拖轮在第 88 帧以编号 8 恢复，分离后第 100 帧仍为编号 8。 |

另存的双船分开航行原片和带框回放用于复查独立漏检记录。该片段在 `failure-events.csv` 中标为 `01_demo_raw`，不计入交会结果。

## 单船迎面航拍仿真

`blender-reference/` 只保留当前单船成果。`approach.blend` 内嵌船模、环境光和随时间变化的泡沫数据。`reference-view.png` 是 4K 渲染，`ppt-detection.png` 来自带框回放。`photograph.jpg` 是 Wilfredo Rodríguez 的实拍参考，单独引用时请保留[原作链接](https://commons.wikimedia.org/wiki/File:Aerial_photograph_of_a_cargo_ship.jpg)与 [CC BY-SA 3.0 许可](https://creativecommons.org/licenses/by-sa/3.0/)。

`approach_raw.mp4` 与 `approach_tracked.mp4` 各 8 秒，1920 × 1080，24 帧/秒。对原片运行 YOLO11s 和 ByteTrack，输入尺寸参数为 1280，检测阈值为 0.10，启用轨迹的阈值为 0.25。

单船在 192 帧中均保持编号 1。第 181、186、187、188 帧各多出一个候选框，均未形成第二条轨迹。结果仅描述这一段单船仿真。检测截图取自第 96 帧，对应 4.00 秒。

`bow-detail.mp4` 在相同时间范围内固定取景，原速展示船首和两舷浪花。`compare.html` 可按部位放大实拍和仿真画面。船浪按视觉效果建模，不能据此推算实船航速或阻力。
