# Transparent Video Keyer

把绿色背景或统一颜色背景的 MP4 视频转换成带透明通道的视频。

默认会自动检测背景颜色，并输出无声音的 ProRes 4444 `.mov`，适合 Final Cut Pro、Premiere、DaVinci Resolve、OBS、直播叠加素材等场景。

## 基本用法

```bash
python3 /Users/qiqi/Work/Dev/products/transparent-video-keyer/scripts/key_video.py input.mp4 --output output_transparent.mov
```

这条命令会自动从视频边缘采样背景颜色，不需要手动指定绿色或其他颜色。

示例：

```bash
python3 /Users/qiqi/Work/Dev/products/transparent-video-keyer/scripts/key_video.py \
  /Users/qiqi/Work/Workspace/02_Projects/YouTubeStudio/05_Live/Assets/mascot/football2.mp4 \
  --output /Users/qiqi/Work/Workspace/02_Projects/YouTubeStudio/05_Live/Assets/mascot/football2_transparent.mov
```

## 常用参数

### 自动检测背景颜色

默认不需要传 `--key-color`。脚本会抽取一帧，并从画面边缘取样，自动推断纯色背景。

```bash
python3 scripts/key_video.py input.mp4 \
  --output output_transparent.mov
```

### 手动指定背景颜色

如果自动检测不准，再使用 `--key-color` 手动指定：

```bash
python3 scripts/key_video.py input.mp4 \
  --key-color 0x009944 \
  --output output_transparent.mov
```

颜色格式使用 `0xRRGGBB`，例如：

- 绿色：`0x009944`
- 纯绿：`0x00ff00`
- 蓝色：`0x0000ff`
- 白色：`0xffffff`

### 调整抠像强度

```bash
python3 scripts/key_video.py input.mp4 \
  --similarity 0.16 \
  --blend 0.03 \
  --output output_transparent.mov
```

建议范围：

- `--similarity 0.12-0.18`：前景细节被误删时调低
- `--similarity 0.20-0.28`：背景残留明显时调高
- `--blend 0.03-0.08`：边缘太硬或有锯齿时调高

### 去掉右下角标记或局部区域

如果视频里有固定位置的小标记、水印、星星等，也可以把指定矩形区域设为透明：

```bash
python3 scripts/key_video.py input.mp4 \
  --transparent-box 1125:555:150:135 \
  --output output_transparent.mov
```

这个功能适合处理右下角的大模型 logo 或其他固定位置标记。

格式是：

```text
x:y:width:height
```

可以多次使用：

```bash
python3 scripts/key_video.py input.mp4 \
  --transparent-box 1125:555:150:135 \
  --transparent-box 0:0:80:80 \
  --output output_transparent.mov
```

### 输出 WebM 透明视频

如果需要网页播放，可以输出 WebM：

```bash
python3 scripts/key_video.py input.mp4 \
  --format webm \
  --output output_transparent.webm
```

### 保留声音

默认成品没有声音。如果确实需要保留原视频声音，使用：

```bash
python3 scripts/key_video.py input.mp4 \
  --keep-audio \
  --output output_transparent.mov
```

## 输出内容

脚本会生成：

- 透明视频：例如 `output_transparent.mov`
- 源视频样帧：用于查看原始背景
- alpha 样帧：用于检查透明通道
- 处理报告：终端输出里会包含自动检测到的 `key_color`、是否启用 `despill`、音频是否移除

如果没有指定 `--samples-dir`，样帧会放在输出文件同名目录里。

## 检查透明通道

运行：

```bash
ffprobe -v error -show_entries stream=codec_name,pix_fmt,width,height,duration \
  -of default=noprint_wrappers=1 output_transparent.mov
```

如果看到类似下面的像素格式，就说明带透明通道：

```text
pix_fmt=yuva444p12le
```

常见带 alpha 的格式包括：

- `yuva444p10le`
- `yuva444p12le`
- `yuva420p`
- `rgba`

## 调参建议

如果前景黑色描边、眼睛、耳机等被抠掉：

```bash
--similarity 0.12 --blend 0.02
```

如果绿色背景还有残留：

```bash
--similarity 0.22 --blend 0.05
```

如果边缘发绿：

绿色背景时脚本会自动启用 despill。不要加 `--no-despill`。

如果主体本身有绿色元素被影响：

```bash
--no-despill
```

并适当降低：

```bash
--similarity 0.12
```

## 注意事项

- 普通 H.264 MP4 通常不适合保存透明通道。
- 推荐输出 `.mov` ProRes 4444，质量高且兼容后期软件。
- 默认输出没有声音，这是为了生成干净的透明叠加素材。
- 需要本机安装 `ffmpeg` 和 `ffprobe`。
- 抠像质量取决于原视频压缩程度、背景均匀度和前景边缘质量。
