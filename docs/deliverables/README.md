# 交付索引

成果合并后，在这里登记对应 Issue、成果路径和检查方式。体积较大的材料可填团队共享盘链接，说明素材来源与版本。

| 任务 | Issue 或 PR | 成果路径或链接 | 检查方式 |
| --- | --- | --- | --- |
| 武子恒 · 整船检测与航迹跟踪首版 | [PR #5](https://github.com/Nobita-H/harbor-sentinel/pull/5) · 12 月 5 日 | [截图与验收记录](ship-tracking-1205.md) · [美工、文案和完整包](https://github.com/Nobita-H/harbor-sentinel/releases/tag/untagged-390d7ef51630ab93ce26) · [场景复现](../../sim/ship_tracking/README.md) | 比对原片、带框视频与逐帧轨迹，复查交会遮挡和重新编号。 |
| 刘仪隆 · 技术4船体与水面图像判读接口 | [Issue #4](https://github.com/Nobita-H/harbor-sentinel/issues/4) · [PR #8](https://github.com/Nobita-H/harbor-sentinel/pull/8) | [接口说明](inspection-tech4.md) · [输入样例](inspection-tech4.example.json) · [`src/inspection/`](../../src/inspection/) | 安装 `src/ship_tracking/requirements.txt` 后运行 `python -m unittest discover -s tests -p 'test_inspection_delivery.py' -v`；检查输出的 `report.json` 状态、裁图和定位图。 |
