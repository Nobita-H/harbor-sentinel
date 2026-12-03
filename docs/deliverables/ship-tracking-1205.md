# 12 月 5 日整船检测与航迹跟踪验收记录

## Gazebo 工程基线

使用 Gazebo Classic 11.15.1、YOLO11s 和 ByteTrack。固定相机 CAM01 拍摄两段独立路线，均为 960 × 540、12 帧/秒、192 帧。推理输入长边为 960，检测阈值为 0.10，跟踪启用阈值为 0.25。以 `boat` 为检测类别，轨迹坐标和船框均使用全画面像素。

| 片段 | 逐帧结果 |
| --- | --- |
| `01_demo_raw.mp4` | 192 帧均有编号 1 和 2 的轨迹。输出船框和短轨迹供演示。 |
| `02_crossing_raw.mp4` | 近船 A 的编号 1 持续 192 帧。远船 B 在第 0–41 帧为编号 2，第 68–72 帧的局部框为编号 6，自第 148 帧起以编号 12 恢复。 |

按原片复查了第 41、53、72、92、117、148 帧。第 53 帧和 117 帧中 B 船还有船体可见，YOLO 只输出近船 A 的检测。第 92 帧记录为全遮挡，不纳入该例的可见船漏检判断。第 148 帧的编号 12 是同一条远船重新出现后的新编号。`failure-events.csv` 给出了帧号、相对时间、候选框数和判读备注。

## 文件对应关系

本地运行目录为 `outputs/12-05-ship-tracking/`。

- `01_demo_raw.mp4` 和 `01_demo_tracked.mp4` 为正常演示的原片与带框回放。
- `02_crossing_raw.mp4` 和 `02_crossing_tracked.mp4` 为独立交会样例。
- `03_failure_raw.mp4` 和 `03_failure_tracked.mp4` 截取交会原片第 36–171 帧，片段时长约 11.3 秒。带框版保留原片帧号。
- `tracks.csv` 每行是一条当前输出的带编号轨迹，`detections.csv` 保留检测候选框，`frame-timeline.csv` 每帧保留一行。

## Blender 展示版

`blender/` 中的两段原片均为 960 × 540、12 帧/秒、144 帧。使用 Blender 4.5.17 LTS 的 Cycles 渲染，将两艘保持实船比例的 CC0 船模放在同一组航线上。公开港湾 HDRI 为水面和船体提供环境光与反射，尾迹随各船航向移动。使用与 Gazebo 工程基线相同的 YOLO11s 权重和 ByteTrack 阈值重新运行。

| 片段 | 逐帧结果 |
| --- | --- |
| `blender/01_demo_tracked.mp4` | 144 帧均有两个检测和两条轨迹，编号 1 和 2 持续到片末。第 72 帧用作 `ppt-detection.png`。 |
| `blender/02_crossing_tracked.mp4` | 两艘船在 144 帧均保持编号 1 和 2。交会期间第 64、70、71、74、75、78 帧额外出现轨迹 5，对照原片判为重复框。 |

`03_crossing_duplicate.mp4` 截取 Blender 带框回放的第 45–104 帧，保留原片帧号。`ppt-crossing.png` 对照第 39、78、110 帧。`harbor-crossing.blend` 为同组交会场景的可编辑工程，含船模、环境贴图、CAM01 和航线动画。

场景使用指定航线的仿真回放。验收范围为固定视角内的整船框和局部编号，跨视角交接留在后续联调。[场景、软件和素材来源](../../sim/ship_tracking/README.md)
