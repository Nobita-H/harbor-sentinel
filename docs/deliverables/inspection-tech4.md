# 技术4 船体与水面图像判读接口

对应任务：[Issue #4](https://github.com/Nobita-H/harbor-sentinel/issues/4)

本次交付把技术4放入仓库，作为技术1检测跟踪和技术3巡检工单之间的图像判读服务。当前版本实现的是可解释的PC质量门控基线，不宣称已经完成水尺自动读数、油膜分割或K230部署。

## 输入任务协议

任务JSON必须包含 `task_id`、`vessel_id` 和 `items`。`task_version`用于技术3重排时防止旧任务覆盖新任务；`voyage_id`、`assigned_uav`、`deadline`由技术2/3提供；每个图片项支持技术1的 `frame_id`、`camera_id`、`track_id`、`captured_at`、`image`、`bbox`。`upload_status`和`received_at`是图传链路附带的接收状态，不属于新的技术编号。

```json
{
  "task_id": "TASK-A07-V1",
  "task_version": 3,
  "vessel_id": "A-07",
  "voyage_id": "VOY-001",
  "assigned_uav": "UAV-02",
  "deadline": "2026-12-04T10:20:00+08:00",
  "items": [{
    "frame_id": "CAM01_000123",
    "camera_id": "CAM01",
    "track_id": 1,
    "image": "path/to/frame.jpg",
    "part": "draft_bow_starboard",
    "bbox": [120, 80, 620, 680],
    "captured_at": "2026-12-04T10:10:00+08:00",
    "received_at": "2026-12-04T10:10:02+08:00",
    "upload_status": "received"
  }]
}
```

## 输出状态

- `岸端可读`：质量门控通过，交给人工复核；不是自动法定读数。
- `需要补拍`：已收到但失焦、反光、曝光或刻度结构不足，给技术3换角度/重新对焦动作。
- `已拍未传`：机端材料存在但岸端未收到，请求图传链路优先补传，并向技术3反馈“无需重复飞行”。
- `尚未拍摄`：逐船必拍清单缺少该部位。

输出的 `report.json`包括 `task_id/task_version/vessel_id/voyage_id/part/frame_id/track_id/captured_at/received_at/status/action/reason_code/quality_score/source_image/crop_image/annotated_image`。技术3按任务版本和帧号接收巡检结果；图传链路只负责传输文件与接收状态，不作为第五个技术模块。

## 与现有技术1的连接

技术1 `track.py`输出 `clip/camera_id/frame_index/timestamp_s/track_id/x_min/y_min/x_max/y_max`。接入层将它们映射为 `frame_id/camera_id/captured_at/track_id/bbox`；`vessel_id`和`task_id`由技术2/3补充。纯视觉轨迹只能支持同视角关联，跨视角合并仍需技术1/2提供身份确认。

## 验收

在仓库根目录运行：

```bash
python -m unittest discover -s tests -p 'test_inspection_delivery.py' -v
```

随后准备一个任务JSON并运行：

```bash
python -m src.inspection.run_inspection path/to/task.json --output outputs/inspection-demo
```

正常结果应在输出目录生成 `report.json`、`crops/` 和 `annotated/`。现场图片、模型权重和大型视频不提交仓库。

## 后续模型边界

水尺标记检测、字符识别、船水分割、载重线参考图比对和油膜分割应继续写入同一回执协议。接入真实模型后不能删除质量门控和拒判状态；模型不确定或材料不可读时必须保留原图并请求补拍。
