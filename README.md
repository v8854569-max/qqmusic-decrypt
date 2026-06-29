# QQ音乐解密工具

将 QQ 音乐客户端下载的加密音乐文件（`.qmc0` / `.mflac` / `.mgg` 等）解密并转换为 **MP3** 格式。

## 功能

- ✅ 支持 QQ 音乐常见加密格式：`.qmc0`, `.qmc3`, `.qmcflac`, `.qmcogg`, `.mflac`, `.mflac0`, `.mgg`, `.mgg1`, `.tkm`
- ✅ 批量拖入文件夹或选择文件
- ✅ 自动解密 + 转为 MP3（可选比特率 128k/192k/256k/320k）
- ✅ GUI 图形界面，操作简单
- ✅ 也支持命令行模式（适合批处理脚本）

## 快速开始

### 方式一：使用打包好的 exe（推荐）

1. 下载 `QQMusicDecrypter.exe`
2. （可选）下载 [ffmpeg.exe](https://ffmpeg.org/download.html) 放到同目录，用于 MP3 格式转换
3. 双击运行

### 方式二：从源码运行

**前提：** 安装 Python 3.8+ 和 ffmpeg

```bash
# 1. 克隆或下载本项目
cd qqmusic-decrypt

# 2. 安装依赖（可选，核心功能仅需标准库）
pip install -r requirements.txt

# 3. 启动 GUI
python qqmusic_decrypt.py

# 4. 或使用命令行模式
python qqmusic_decrypt.py --cli "D:\QQMusic\Download" -o "D:\Output"
```

## GUI 使用说明

1. 点击 **选择文件** 或 **选择文件夹** 添加加密音乐文件
2. 设置 **输出目录**（默认桌面 `QQMusicDecrypted` 文件夹）
3. 勾选 **转换为 MP3** 并选择比特率（推荐 320k 高品质）
4. 点击 **开始处理**
5. 等待进度条走完，输出目录里就是可播放的 MP3 文件

## 命令行选项

```
python qqmusic_decrypt.py --cli <输入路径> [选项]

选项:
  -o, --output <目录>     输出目录（默认: 输入目录/Decrypted）
  --no-mp3                只解密不转 MP3（保留原始 FLAC/OGG 格式）
  -b, --bitrate <比特率>  MP3 比特率: 128k, 192k, 256k, 320k (默认 320k)

示例:
  python qqmusic_decrypt.py --cli ./music -o ./output -b 320k
  python qqmusic_decrypt.py --cli song.qmc0 --no-mp3
```

## 自己打包为 exe

在 **Windows** 上：

```batch
# 1. 安装 Python 3.8+
# 2. 安装 PyInstaller
pip install pyinstaller

# 3. (可选) 下载 ffmpeg.exe 放到 build_exe.bat 同目录
# 4. 运行打包脚本
cd qqmusic-decrypt
build_exe.bat
```

生成的 exe 在 `dist/QQMusicDecrypter.exe`。

## 常见问题

**Q: 提示"未找到 ffmpeg"？**
A: 解密不需要 ffmpeg，但转换为 MP3 需要。下载 [ffmpeg](https://ffmpeg.org/download.html) 放到程序同目录或添加到系统 PATH。

**Q: 解密后的文件无法播放？**
A: 某些新版 QQ 音乐加密格式（如 .mgg 的特定版本）可能尚未完全支持。请确保使用最新版工具。

**Q: 支持网易云/酷狗/酷我音乐吗？**
A: 本工具专为 QQ 音乐设计。如需解密其他平台，推荐使用 [Unlock Music](https://git.unlock-music.dev/um/web) 网页版。

## 技术说明

- 解密算法参考 [unlock-music](https://git.unlock-music.dev/um/web) 开源项目
- QMCv1 (.qmc0/.qmc3/.qmcflac)：StaticCipher，基于 S-box 的固定 XOR
- QMCv2 (.mflac/.mgg)：TEA 解密密钥 + MapCipher/RC4Cipher
- 音频转换调用 FFmpeg (`libmp3lame` 编码器)
- GUI 使用 Python tkinter 标准库

## ⚠ 法律声明

本工具仅供**个人合法拥有**的音乐文件格式转换使用。请遵守当地版权法律法规，不要将本工具用于侵犯他人著作权的行为。

## 开源协议

MIT License
