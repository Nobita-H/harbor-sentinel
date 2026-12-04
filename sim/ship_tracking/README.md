# 整船检测与航迹跟踪

三组仿真分别用于单船航拍展示、双船交会复查和 Gazebo 工程验证。每组使用固定相机 CAM01，独立运行整船检测与跟踪。各场景只保留当前交付成果。[查看验收记录](../../docs/deliverables/ship-tracking-1205.md)

| 相对 `outputs/ship-tracking/` 的目录 | 场景 | 原片规格 |
| --- | --- | --- |
| `blender-reference/` | 单船迎面航拍 | 1920 × 1080，24 帧/秒，192 帧 |
| `blender-aerial/` | 集装箱船与拖轮相向交会 | 1920 × 1080，12 帧/秒，144 帧 |
| `gazebo/` | Gazebo 分开航行与交会两段 | 960 × 540，12 帧/秒，每段 192 帧 |

## 查看工程与结果

已有 Blender 工程时，可直接打开 `blender-reference/approach.blend` 或 `blender-aerial/harbor-crossing.blend`，按 F12 渲染当前帧。若设备不支持 OptiX，在 Cycles 渲染设置中选择 CPU，并将降噪器改为 OpenImageDenoise。单船工程默认停在 Blender 第 97 帧，对应视频第 96 帧、4.00 秒。

带框视频由 [YOLO11s](https://docs.ultralytics.com/models/yolo11/) 检测全画面的 `boat` 类，再由 [ByteTrack](https://github.com/FoundationVision/ByteTrack) 分配编号。每个目录分别保存三份记录。

- `tracks.csv` 记录有效轨迹、置信度和边界框。坐标为原片像素，原点在左上角。编号只在当前片段和视角内使用。
- `detections.csv` 记录达到检测阈值的候选框。部分候选框可能没有对应轨迹。
- `frame-timeline.csv` 每帧一行，保留无轨迹的帧。用 `clip`、`camera_id`、`frame_index` 对照另外两表。`frame_index` 从 0 起算，`timestamp_s` 是相对原片开头的秒数。

## 从验收包原片复跑跟踪

本机已有三组原片时，直接在项目根目录运行。另行取得验收包时，解压到独立目录，在包含 `sim/` 和 `src/` 的根目录打开 Bash。若使用早期 GitHub 附件，将下方 `out` 改为解压后实际包含三个场景的目录。准备 uv、curl 和系统 FFmpeg。

先准备环境。已有可用的 Python 环境时，可以把 `tracking_python` 指向该解释器并跳过安装。复跑结果另存到 `outputs/tmp/recheck/`。下载脚本校验权重的 SHA-256。

```bash
out=outputs/ship-tracking
cache="$HOME/.cache/harbor-sentinel"
tracking_python="$cache/python/bin/python"
mkdir -p "$cache"
[ -x "$tracking_python" ] || uv venv --python 3.12 "$cache/python"
uv pip install --python "$tracking_python" --index-url https://download.pytorch.org/whl/cpu \
  torch==2.8.0 torchvision==0.23.0
uv pip install --python "$tracking_python" -r src/ship_tracking/requirements.txt
export YOLO_CONFIG_DIR="$cache/ultralytics"
weights="$PWD/weights/yolo11s.pt"
if [ ! -f "$weights" ]; then
  "$tracking_python" sim/ship_tracking/prepare_assets.py --weights-only
  weights="$cache/weights/yolo11s.pt"
fi
```

只重建场景时，跳到下一节。已有完整原片时，用下列命令复跑检测。

```bash
"$tracking_python" src/ship_tracking/track.py "$out/blender-reference/approach_raw.mp4" \
  --weights "$weights" --image-size 1280 --source-label 'BLENDER SIM' --output outputs/tmp/recheck/blender-reference
"$tracking_python" src/ship_tracking/track.py "$out/blender-aerial/"0[12]_*_raw.mp4 \
  --weights "$weights" --source-label 'BLENDER SIM' --output outputs/tmp/recheck/blender-aerial
"$tracking_python" src/ship_tracking/track.py "$out/gazebo/"0[12]_*_raw.mp4 \
  --weights "$weights" --output outputs/tmp/recheck/gazebo
```

每次运行会重写输出目录的三份 CSV。同一场景的多段原片需要一起传入。按片名和帧号核对 `frame-timeline.csv`，再对照候选框与轨迹。人工可见性记录保存在原验收目录的 `failure-events.csv`。

## 从源码重建场景

以下步骤沿用上面的终端变量。为避免覆盖验收包，先将 `out` 改到新的目录，例如 `out=outputs/tmp/rebuild`。

只做 Gazebo 时，直接跳到最后一节。首次准备公开素材需要联网。

从脚本重建 Blender 场景还需要 Blender 4.5 LTS、Node.js 20 和 [Khronos KTX 工具](https://github.com/KhronosGroup/KTX-Software/releases)。下列脚本将 tevy 的 GLB 压缩网格和 KTX2 贴图转换成普通网格与内嵌 PNG。若 `ktx` 不在 PATH 中，可用 `--ktx` 指定可执行文件。

```bash
aerial_node="$cache/tools/gltf"
npm install --prefix "$aerial_node" @gltf-transform/core@4.2.1 \
  @gltf-transform/extensions@4.2.1 @gltf-transform/functions@4.2.1 meshoptimizer@0.24.0
"$tracking_python" -m sim.ship_tracking.blender.prepare_aerial_assets --node-packages "$aerial_node"
```

两个 Blender 场景均使用 tevy 的 [Container Ship](https://tevy.dev/models/container-ship) 和 Poly Haven 的 [Simon’s Town Harbour 环境光](https://polyhaven.com/a/simons_town_harbour)。交会场景还使用 tevy 的 [Harbour Tug](https://tevy.dev/models/tugboat)。船模使用 v1 LOD0，船模与环境光均为 CC0。

## 单船迎面航拍

场景参考 Wilfredo Rodríguez 的[货船航拍照片](https://commons.wikimedia.org/wiki/File:Aerial_photograph_of_a_cargo_ship.jpg)（[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)）。`blender-reference/photograph.jpg` 仅供构图和光影对照。仿真船调整了甲板箱位，补建两台收拢的吊机，并在船壳和箱顶加入漆面磨损。

海面使用 Blender Ocean 波谱和多尺度风浪。泡沫粒团在船首和两舷产生，脱离船体后横向漂移、扩散和消散。工程内嵌随时间变化的泡沫密度和浪高。海面材质按世界坐标读取这些数据，让船驶过后留下的白沫随水面起伏。浪花用于视觉仿真，未进行计算流体力学验证，不能据此推算实船阻力或航速。

`wake_flow.py` 根据这段直线航行预先计算白沫、水下气泡和浪高，`reference_wake.py` 将数据打包进工程并在相邻时刻间插值。直接打开工程即可逐帧渲染。如果改变船速或航线，需要相应调整并重新计算这组数据，否则泡沫位置会与船体错开。

下列命令生成可编辑工程、4K 静帧和视频。静帧单独渲染 64 个采样，视频每帧 18 个采样。只需工程和静帧时，省略 `--frames` 并跳过编码与跟踪。

```bash
ref="$out/blender-reference"
blender -b --python-exit-code 1 -P sim/ship_tracking/blender/reference_scene.py -- \
  "$ref" --samples 18 --still --frames "$ref/frames"
ffmpeg -framerate 24 -start_number 1 -i "$ref/frames/frame_%04d.png" \
  -frames:v 192 -c:v libx264 -preset fast -threads 5 -crf 15 -pix_fmt yuv420p \
  -movflags +faststart "$ref/approach_raw.mp4"
ffmpeg -framerate 24 -start_number 1 -i "$ref/frames/frame_%04d.png" \
  -frames:v 192 -vf crop=864:648:528:384 -c:v libx264 -crf 14 \
  -pix_fmt yuv420p -movflags +faststart "$ref/bow-detail.mp4"
"$tracking_python" src/ship_tracking/track.py "$ref/approach_raw.mp4" \
  --weights "$cache/weights/yolo11s.pt" --image-size 1280 \
  --source-label 'BLENDER SIM' --output "$ref"
```

运行 `"$tracking_python" -m unittest discover -s tests -p 'test_ship_tracking_wake.py' -v` 可检查离船泡沫的横漂、滞后和消散，以及相邻时刻的数据边界。

## 双船交会复查

相机从较低的角度观察两船交会，便于复查局部遮挡、漏检和换号。此场景的海面底色使用 Milandrial D 的 [Abstract Aerial View of Ocean Water Texture](https://www.pexels.com/photo/abstract-aerial-view-of-ocean-water-texture-30537410/)，按 [Pexels 许可](https://www.pexels.com/license/)裁切并降噪。反射、波纹和尾迹由 Blender 生成。

只看一帧时可先渲染交会预览。Blender 第 73 帧对应原片第 72 帧。

```bash
blender -b --python-exit-code 1 -P sim/ship_tracking/blender/blender_scene.py -- crossing \
  "$out/preview" --aerial-materials --ray-traced --seconds 12 \
  --resolution-scale 50 --samples 2 --preview-frame 73
```

生成完整工程、原片和跟踪结果时运行以下命令。

```bash
cross="$out/blender-aerial"
mkdir -p "$cross"
blender -b --python-exit-code 1 -P sim/ship_tracking/blender/blender_scene.py -- crossing \
  "$cross/crossing-frames" --aerial-materials --ray-traced \
  --seconds 12 --resolution-scale 200 --samples 20 \
  --blend "$cross/harbor-crossing.blend"
ffmpeg -framerate 12 -start_number 1 -i "$cross/crossing-frames/frame_%04d.png" \
  -frames:v 144 -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart \
  "$cross/02_crossing_raw.mp4"
# 同一目录已有独立双船片段时，一并跟踪，保留两段各自的逐帧记录。
clips=("$cross/02_crossing_raw.mp4")
if [ -f "$cross/01_demo_raw.mp4" ]; then
  clips=("$cross/01_demo_raw.mp4" "${clips[@]}")
fi
"$tracking_python" src/ship_tracking/track.py "${clips[@]}" \
  --weights "$cache/weights/yolo11s.pt" --source-label 'BLENDER SIM' --output "$cross"
```

## Gazebo 工程基线

使用 Gazebo Classic 11 及开发库、支持 C++17 的 g++、`pkg-config` 和可渲染虚拟相机画面的图形环境。将 `GAZEBO_PREFIX` 设置为包含 `bin/gzserver` 和 `lib/pkgconfig` 的安装目录。船模来自 [Grab3D 货船](https://grab3d.com/models/vehicles/cargo-ship/) 和 [Mint 集装箱船](https://mint.gg/free-3d-models/cargo-container-ship)，均为 CC0。OBJ 底色亮度按 Gazebo 的材质读取方式作了调整。

```bash
"$tracking_python" sim/ship_tracking/prepare_assets.py
gaz="$out/gazebo"
"$tracking_python" -m sim.ship_tracking.gazebo.render demo "$gaz/01_demo_raw.mp4" --gazebo "$GAZEBO_PREFIX"
"$tracking_python" -m sim.ship_tracking.gazebo.render crossing "$gaz/02_crossing_raw.mp4" --gazebo "$GAZEBO_PREFIX"
"$tracking_python" src/ship_tracking/track.py "$gaz/01_demo_raw.mp4" "$gaz/02_crossing_raw.mp4" \
  --weights "$cache/weights/yolo11s.pt" --output "$gaz"
```
