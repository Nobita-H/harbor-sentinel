# 整船检测与航迹跟踪首版

固定相机 CAM01 拍摄两艘模型船。`demo` 是两船分开航行的演示片段，`crossing` 是相向交会的独立复查片段。Gazebo 与 Blender 读取同一份航线参数，Blender 版本换用了更接近实船尺寸比例的模型，分别对原片运行检测和跟踪。

## 环境和素材

- Gazebo Classic 11、Blender 4.5 LTS、Python 3.12、C++17 编译器、`pkg-config` 和 FFmpeg。Gazebo 环境需要能启动 RGB 相机。
- 准备一个 Python 虚拟环境，安装 CPU 版 PyTorch 2.8.0、TorchVision 0.23.0 和 [跟踪依赖](../../src/ship_tracking/requirements.txt)。
- `prepare_assets.py` 把模型和权重存入 `~/.cache/harbor-sentinel`，检查 SHA-256，并将 Gazebo 使用的网格准备成 OBJ。
- Blender 船模来源为 Innerscene 的 [Panamax 集装箱船](https://www.innerscene.com/tools/library/3d-parts/container-ship-loaded-5ee3b06d) 和 [Supramax 散货船](https://www.innerscene.com/tools/library/3d-parts/bulk-carrier-09d386fa)，均为 CC0。场景内保持各自比例并统一缩放。
- Blender 的环境光和水面反射使用 [Poly Haven 的 Simon’s Town Harbour 实拍 HDRI](https://polyhaven.com/a/simons_town_harbour)，授权为 CC0。船尾泡沫在场景内按船头方向生成。
- Gazebo 工程版使用 [Grab3D 货船](https://grab3d.com/models/vehicles/cargo-ship/) 和 [Mint 集装箱船](https://mint.gg/free-3d-models/cargo-container-ship)，均为 CC0。OBJ 底色亮度按 Gazebo 的材质读取方式作了调整。
- 全画面检测采用 [Ultralytics YOLO11s](https://docs.ultralytics.com/models/yolo11/)，输出 `boat` 类。编号关联采用 [ByteTrack](https://github.com/FoundationVision/ByteTrack)。

## 从仓库根目录运行

```bash
uv venv --python 3.12 ~/.cache/harbor-sentinel/python
tracking_python="$HOME/.cache/harbor-sentinel/python/bin/python"
uv pip install --python "$tracking_python" --index-url https://download.pytorch.org/whl/cpu \
  torch==2.8.0 torchvision==0.23.0
uv pip install --python "$tracking_python" -r src/ship_tracking/requirements.txt
"$tracking_python" sim/ship_tracking/prepare_assets.py
```

Gazebo 工程版的渲染命令如下。将 `GAZEBO_PREFIX` 设置为本机安装目录。

```bash
out=outputs/12-05-ship-tracking
python3 sim/ship_tracking/render.py demo "$out/01_demo_raw.mp4" --gazebo "$GAZEBO_PREFIX"
python3 sim/ship_tracking/render.py crossing "$out/02_crossing_raw.mp4" --gazebo "$GAZEBO_PREFIX"
"$tracking_python" src/ship_tracking/track.py "$out/01_demo_raw.mp4" "$out/02_crossing_raw.mp4" \
  --weights "$HOME/.cache/harbor-sentinel/weights/yolo11s.pt" --output "$out"
```

Blender 展示版沿用相同的两组航线。下面以 `crossing` 为例，用 Cycles 生成 144 帧并编码成 MP4。`demo` 同理，使用独立帧目录并去掉 `--blend` 参数。带 `--blend` 时会把场景和贴图打包到可编辑的 Blender 工程文件中。

```bash
mkdir -p "$out/blender"
blender -b --python-exit-code 1 --python sim/ship_tracking/blender_scene.py -- crossing \
  "$out/blender/crossing-frames" --ray-traced --seconds 12 --samples 12 \
  --blend "$out/blender/harbor-crossing.blend"
ffmpeg -framerate 12 -start_number 1 -i "$out/blender/crossing-frames/frame_%04d.jpg" \
  -frames:v 144 -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart \
  "$out/blender/02_crossing_raw.mp4"
"$tracking_python" src/ship_tracking/track.py "$out/blender/01_demo_raw.mp4" \
  "$out/blender/02_crossing_raw.mp4" --weights "$HOME/.cache/harbor-sentinel/weights/yolo11s.pt" \
  --output "$out/blender" --source-label 'BLENDER SIM'
```

两种场景的原片都是 960 × 540、12 帧/秒。`tracks.csv` 的坐标为全画面像素坐标，原点在左上角。`frame_index` 从 0 起算，`timestamp_s` 是相对视频开头的秒数。`track_id` 只在当前片段和视角内使用。`detections.csv` 记录达到检测阈值的候选框，`frame-timeline.csv` 保留每一帧的检测数、跟踪数与编号，即使该帧无有效轨迹也保留一行。
