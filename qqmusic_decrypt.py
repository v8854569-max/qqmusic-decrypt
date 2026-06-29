#!/usr/bin/env python3
"""
QQ音乐加密文件解密 + MP3 转换工具
============================================
支持格式: .qmc0, .qmc3, .qmcflac, .qmcogg, .mflac, .mflac0, .mgg, .mgg1, .tkm

解密算法参考 unlock-music 开源项目 (git.unlock-music.dev)
音频转换依赖 ffmpeg
GUI 使用 tkinter (Python 自带)

用法:
    python qqmusic_decrypt.py          # 启动 GUI
    python qqmusic_decrypt.py --cli <输入目录> [--output <输出目录>]  # 命令行模式
"""

import os
import sys
import struct
import math
import base64
import subprocess
import threading
import queue
import shutil
import tempfile
import time
from pathlib import Path

# tkinter 延迟处理: GUI 模式才需要
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    HAS_TK = True
except ImportError:
    HAS_TK = False

# ============================================================
#  常量
# ============================================================

# StaticCipher 替换盒 (256 字节) — 来自 unlock-music qmc_cipher.hpp
STATIC_CIPHER_BOX = bytes([
    0x77, 0x48, 0x32, 0x73, 0xDE, 0xF2, 0xC0, 0xC8,
    0x95, 0xEC, 0x30, 0xB2, 0x51, 0xC3, 0xE1, 0xA0,
    0x9E, 0xE6, 0x9D, 0xCF, 0xFA, 0x7F, 0x14, 0xD1,
    0xCE, 0xB8, 0xDC, 0xC3, 0x4A, 0x67, 0x93, 0xD6,
    0x28, 0xC2, 0x91, 0x70, 0xCA, 0x8D, 0xA2, 0xA4,
    0xF0, 0x08, 0x61, 0x90, 0x7E, 0x6F, 0xA2, 0xE0,
    0xEB, 0xAE, 0x3E, 0xB6, 0x67, 0xC7, 0x92, 0xF4,
    0x91, 0xB5, 0xF6, 0x6C, 0x5E, 0x84, 0x40, 0xF7,
    0xF3, 0x1B, 0x02, 0x7F, 0xD5, 0xAB, 0x41, 0x89,
    0x28, 0xF4, 0x25, 0xCC, 0x52, 0x11, 0xAD, 0x43,
    0x68, 0xA6, 0x41, 0x8B, 0x84, 0xB5, 0xFF, 0x2C,
    0x92, 0x4A, 0x26, 0xD8, 0x47, 0x6A, 0x7C, 0x95,
    0x61, 0xCC, 0xE6, 0xCB, 0xBB, 0x3F, 0x47, 0x58,
    0x89, 0x75, 0xC3, 0x75, 0xA1, 0xD9, 0xAF, 0xCC,
    0x08, 0x73, 0x17, 0xDC, 0xAA, 0x9A, 0xA2, 0x16,
    0x41, 0xD8, 0xA2, 0x06, 0xC6, 0x8B, 0xFC, 0x66,
    0x34, 0x9F, 0xCF, 0x18, 0x23, 0xA0, 0x0A, 0x74,
    0xE7, 0x2B, 0x27, 0x70, 0x92, 0xE9, 0xAF, 0x37,
    0xE6, 0x8C, 0xA7, 0xBC, 0x62, 0x65, 0x9C, 0xC2,
    0x08, 0xC9, 0x88, 0xB3, 0xF3, 0x43, 0xAC, 0x74,
    0x2C, 0x0F, 0xD4, 0xAF, 0xA1, 0xC3, 0x01, 0x64,
    0x95, 0x4E, 0x48, 0x9F, 0xF4, 0x35, 0x78, 0x95,
    0x7A, 0x39, 0xD6, 0x6A, 0xA0, 0x6D, 0x40, 0xE8,
    0x4F, 0xA8, 0xEF, 0x11, 0x1D, 0xF3, 0x1B, 0x3F,
    0x3F, 0x07, 0xDD, 0x6F, 0x5B, 0x19, 0x30, 0x19,
    0xFB, 0xEF, 0x0E, 0x37, 0xF0, 0x0E, 0xCD, 0x16,
    0x49, 0xFE, 0x53, 0x47, 0x13, 0x1A, 0xBD, 0xA4,
    0xF1, 0x40, 0x19, 0x60, 0x0E, 0xED, 0x68, 0x09,
    0x06, 0x5F, 0x4D, 0xCF, 0x3D, 0x1A, 0xFE, 0x20,
    0x77, 0xE4, 0xD9, 0xDA, 0xF9, 0xA4, 0x2B, 0x76,
    0x1C, 0x71, 0xDB, 0x00, 0xBC, 0xFD, 0x0C, 0x6C,
    0xA5, 0x47, 0xF7, 0xF6, 0x00, 0x79, 0x4A, 0x11,
])

# TEA 密钥 (16 字节) — 来自 unlock-music qmc_key.hpp
MIX_KEY_1 = bytes([
    0x33, 0x38, 0x36, 0x5A, 0x4A, 0x59, 0x21, 0x40,
    0x23, 0x2A, 0x24, 0x25, 0x5E, 0x26, 0x29, 0x28,
])

MIX_KEY_2 = bytes([
    0x2A, 0x2A, 0x23, 0x21, 0x28, 0x23, 0x24, 0x25,
    0x26, 0x5E, 0x61, 0x31, 0x63, 0x5A, 0x2C, 0x54,
])

# TEA 算法常数
TEA_DELTA = 0x9E3779B9
TEA_ROUNDS = 32
TEA_SUM_INIT = (TEA_DELTA * TEA_ROUNDS) & 0xFFFFFFFF  # 0xC6EF3720

# Cipher 分段大小
FIRST_SEGMENT_SIZE = 0x80   # 128 字节
SEGMENT_SIZE = 5120          # RC4 分段大小
MAP_OFFSET_V1 = 71214        # MapCipher 索引偏移 (十进制)
MAX_OFFSET_WRAP = 0x7FFF     # offset 回绕上限

# 支持的加密格式 → 解密后扩展名
QMC_EXT_MAP = {
    '.qmc0': '.mp3',
    '.qmc3': '.mp3',
    '.qmc2': '.m4a',
    '.qmc4': '.m4a',
    '.qmc6': '.m4a',
    '.qmc8': '.m4a',
    '.qmcflac': '.flac',
    '.qmcogg': '.ogg',
    '.tkm': '.m4a',
    '.mflac': '.flac',
    '.mflac0': '.flac',
    '.mgg': '.ogg',
    '.mgg1': '.ogg',
    '.mggl': '.ogg',
}


# ============================================================
#  TEA 解密 (腾讯定制版, 32 轮)
# ============================================================

def _tea_decrypt_block(v0: int, v1: int, k: tuple) -> tuple:
    """解密一个 8 字节块 (Tencent TEA 变体, 32 轮)"""
    s = TEA_SUM_INIT
    k0, k1, k2, k3 = k
    for _ in range(TEA_ROUNDS):
        v1 = (v1 - (((v0 << 4) + k2) ^ (v0 + s) ^ ((v0 >> 5) + k3))) & 0xFFFFFFFF
        s = (s - TEA_DELTA) & 0xFFFFFFFF
        v0 = (v0 - (((v1 << 4) + k0) ^ (v1 + s) ^ ((v1 >> 5) + k1))) & 0xFFFFFFFF
    return v0, v1


def _tea_decrypt_ecb(data: bytes, key: bytes) -> bytes:
    """ECB 模式 TEA 解密"""
    if len(key) != 16:
        raise ValueError(f"TEA 密钥必须为 16 字节, 当前 {len(key)} 字节")
    k = struct.unpack('>4I', key)
    result = bytearray()
    for i in range(0, len(data), 8):
        block = data[i:i + 8]
        need = 8 - len(block)
        if need:
            block = block + b'\x00' * need
        v0, v1 = struct.unpack('>2I', block)
        v0, v1 = _tea_decrypt_block(v0, v1, k)
        result.extend(struct.pack('>2I', v0, v1))
    return bytes(result[:len(data)])


def _simple_make_key(salt: int, length: int) -> bytes:
    """生成简单密钥 (对应 C++ 的 simpleMakeKey)"""
    key = bytearray(length)
    for i in range(length):
        tmp = math.tan(float(salt) + float(i) * 0.1)
        key[i] = int(abs(tmp) * 100.0) & 0xFF
    return bytes(key)


def _derive_key_v1(raw_key: bytes) -> bytes:
    """
    V1 密钥派生:
    1. simpleMakeKey(106, 8) 生成 8 字节
    2. 与 raw_key 前 8 字节交织构成 16 字节 TEA 密钥
    3. TEA 解密 raw_key 剩余部分
    """
    simple_key = _simple_make_key(106, 8)

    # 交织构建 16 字节 TEA 密钥
    tea_key = bytearray(16)
    for i in range(8):
        tea_key[i * 2] = simple_key[i]
        tea_key[i * 2 + 1] = raw_key[i] if i < len(raw_key) else 0

    if len(raw_key) > 8:
        encrypted_tail = raw_key[8:]
        decrypted_tail = _tea_decrypt_ecb(encrypted_tail, bytes(tea_key))
        return raw_key[:8] + decrypted_tail
    return raw_key


def _derive_key_v2(raw_key: bytes) -> bytes:
    """
    V2 密钥派生:
    1. 去掉 "QQMusic EncV2,Key:" 前缀
    2. Base64 解码
    3. 用 MIX_KEY_1 做 TEA 解密
    4. 用 MIX_KEY_2 做 TEA 解密
    5. Base64 解码得到最终密钥
    """
    prefix = b'QQMusic EncV2,Key:'
    if raw_key.startswith(prefix):
        key_part = raw_key[len(prefix):]
        buf = base64.b64decode(key_part)
        buf = _tea_decrypt_ecb(buf, MIX_KEY_1)
        buf = _tea_decrypt_ecb(buf, MIX_KEY_2)
        return base64.b64decode(buf)
    return raw_key


def derive_key(raw_key_data: bytes) -> bytes:
    """
    顶层密钥派生: Base64 解码 → V2 检测 → V1 派生
    """
    # Step 1: Base64 解码
    try:
        raw_key = base64.b64decode(raw_key_data)
    except Exception:
        return b''

    # Step 2: 检查 V2 前缀
    if raw_key.startswith(b'QQMusic EncV2,Key:'):
        return _derive_key_v2(raw_key)

    # Step 3: V1 派生
    return _derive_key_v1(raw_key)


# ============================================================
#  Cipher 类
# ============================================================

class StaticCipher:
    """
    QMCv1 静态密码 — 基于 offset 的 S-box XOR
    适用于 .qmc0, .qmc3, .qmcflac, .qmcogg, .tkm 等旧格式
    """

    @staticmethod
    def _get_mask(offset: int) -> int:
        if offset > MAX_OFFSET_WRAP:
            offset %= MAX_OFFSET_WRAP
        idx = (offset * offset + 27) & 0xFF
        return STATIC_CIPHER_BOX[idx]

    @classmethod
    def decrypt(cls, buf: bytearray, offset: int) -> None:
        """原地解密 buf (从 offset 位置开始)"""
        for i in range(len(buf)):
            buf[i] ^= cls._get_mask(offset + i)


class MapCipher:
    """
    QMC MapCipher — 基于密钥的循环 XOR + 旋转
    适用于短密钥 (< 300 字节) 的 QMC 格式
    """

    def __init__(self, key: bytes):
        self.key = key
        self.size = len(key)

    @staticmethod
    def _rotate(value: int, bits: int) -> int:
        """8 位循环左移"""
        rotate = (bits + 4) % 8
        left = (value << rotate) & 0xFF
        right = value >> (8 - rotate)
        return left | right

    def _get_mask(self, offset: int) -> int:
        if offset > MAX_OFFSET_WRAP:
            offset %= MAX_OFFSET_WRAP
        idx = (offset * offset + MAP_OFFSET_V1) % self.size
        return self._rotate(self.key[idx], idx & 0x7)

    def decrypt(self, buf: bytearray, offset: int) -> None:
        for i in range(len(buf)):
            buf[i] ^= self._get_mask(offset + i)


class RC4Cipher:
    """
    QMC RC4Cipher — 定制 RC4 变体, 按 5120 字节分段处理
    适用于长密钥 (> 300 字节) 的 QMCv2 格式 (.mflac, .mgg 等)
    """

    def __init__(self, key: bytes):
        self.key = key
        self.n = len(key)

        # 标准 RC4 KSA (Key Scheduling Algorithm)
        self._box = list(range(self.n))
        j = 0
        for i in range(self.n):
            j = (j + self._box[i] + key[i % self.n]) % self.n
            self._box[i], self._box[j] = self._box[j], self._box[i]

        # 计算 hash (用于 segment skip)
        self._hash = self._compute_hash()

    def _compute_hash(self) -> int:
        """将所有非零 key 字节相乘 (模拟 uint32 溢出, 对应 Go 的 getHash)"""
        h = 1
        for v in self.key:
            if v == 0:
                continue
            full_product = h * v          # Python 不溢出, 保留完整乘积
            next_h = full_product & 0xFFFFFFFF  # 模拟 uint32 截断
            if next_h == 0 or full_product > 0xFFFFFFFF:
                break
            h = next_h
        return h

    def _segment_skip(self, segment_id: int) -> int:
        """计算每个分段的跳过量"""
        seed = self.key[segment_id % self.n]
        if seed == 0:
            return 0
        idx = int((self._hash / ((segment_id + 1) * seed)) * 100.0)
        return idx % self.n

    def _decrypt_first_segment(self, buf: bytearray, offset: int) -> None:
        """前 128 字节使用简单异或"""
        for i in range(len(buf)):
            seg_id = offset + i
            skip = self._segment_skip(seg_id)
            buf[i] ^= self.key[skip]

    def _decrypt_segment(self, buf: bytearray, offset: int) -> None:
        """使用 RC4 PRGA 解密一个分段"""
        box = self._box[:]  # 复制 S-box
        j = k = 0
        seg_id = offset // SEGMENT_SIZE
        skip_len = (offset % SEGMENT_SIZE) + self._segment_skip(seg_id)

        # 预热: 跳过前面的字节
        for _ in range(skip_len):
            j = (j + 1) % self.n
            k = (box[j] + k) % self.n
            box[j], box[k] = box[k], box[j]

        # 解密
        for i in range(len(buf)):
            j = (j + 1) % self.n
            k = (box[j] + k) % self.n
            box[j], box[k] = box[k], box[j]
            buf[i] ^= box[(box[j] + box[k]) % self.n]

    def decrypt(self, buf: bytearray, offset: int) -> None:
        """分段感知的完整解密流程"""
        total = len(buf)
        processed = 0

        # Phase 1: 前 128 字节用简单异或
        if offset < FIRST_SEGMENT_SIZE:
            block = min(total, FIRST_SEGMENT_SIZE - offset)
            self._decrypt_first_segment(buf[:block], offset)
            processed += block
            offset += block
            if processed >= total:
                return

        # Phase 2: 对齐到 SEGMENT_SIZE 边界
        if offset % SEGMENT_SIZE != 0:
            block = min(total - processed, SEGMENT_SIZE - (offset % SEGMENT_SIZE))
            self._decrypt_segment(buf[processed:processed + block], offset)
            processed += block
            offset += block
            if processed >= total:
                return

        # Phase 3: 满分段
        while total - processed > SEGMENT_SIZE:
            self._decrypt_segment(buf[processed:processed + SEGMENT_SIZE], offset)
            processed += SEGMENT_SIZE
            offset += SEGMENT_SIZE

        # Phase 4: 尾部
        if total - processed > 0:
            self._decrypt_segment(buf[processed:], offset)


# ============================================================
#  密钥提取 (文件尾部解析)
# ============================================================

def _extract_key_and_audio_len(filepath: str) -> tuple:
    """
    从文件尾部提取密钥和音频数据长度
    返回 (decoded_key: bytes, audio_length: int)
    decoded_key 为空表示无内嵌密钥 (回退到 StaticCipher)
    """
    file_size = os.path.getsize(filepath)
    if file_size < 12:
        return b'', file_size

    with open(filepath, 'rb') as f:
        # 读取最后 4 字节判断格式
        f.seek(-4, os.SEEK_END)
        suffix = f.read(4)

        if suffix == b'QTag':
            return _parse_qtag(f, file_size)
        elif suffix == b'STag':
            return _parse_stag(f, file_size)
        else:
            return _parse_legacy(f, file_size)


def _parse_qtag(f, file_size: int) -> tuple:
    """
    QTag 格式: ...audio_data... | meta_csv | meta_len(4B BE) | 'QTag'
    meta_csv 格式: "base64key,songId,..."
    """
    try:
        f.seek(-8, os.SEEK_END)
        raw_meta_len = struct.unpack('>I', f.read(4))[0]

        if raw_meta_len <= 0 or raw_meta_len > file_size - 8:
            return b'', file_size

        audio_len = file_size - 8 - raw_meta_len
        f.seek(audio_len)
        raw_meta = f.read(raw_meta_len).decode('utf-8', errors='ignore')

        # 解析 CSV: 第一项是 base64 编码的密钥
        items = raw_meta.split(',')
        if items:
            encoded_key = items[0].strip()
            try:
                decoded_key = derive_key(encoded_key.encode('ascii'))
                return decoded_key, audio_len
            except Exception:
                return b'', audio_len
    except Exception:
        pass
    return b'', file_size


def _parse_stag(f, file_size: int) -> tuple:
    """
    STag 格式: ...audio_data... | meta_len(4B BE) | 'STag'
    无内嵌密钥, 回退到 StaticCipher
    """
    try:
        f.seek(-8, os.SEEK_END)
        raw_meta_len = struct.unpack('>I', f.read(4))[0]

        if 0 < raw_meta_len < file_size - 8:
            audio_len = file_size - 8 - raw_meta_len
            return b'', audio_len
    except Exception:
        pass
    return b'', file_size


def _parse_legacy(f, file_size: int) -> tuple:
    """
    旧版格式: ...audio_data... | key_data(N 字节, NUL 补齐) | key_len(4B LE)
    key_len 必须是 1-0xFFFF 之间的值
    """
    try:
        f.seek(-4, os.SEEK_END)
        raw_key_len_bytes = f.read(4)
        raw_key_len = struct.unpack('<I', raw_key_len_bytes)[0]

        # 合理性检查
        if raw_key_len == 0 or raw_key_len > 0xFFFF or raw_key_len >= file_size - 4:
            return b'', file_size

        audio_len = file_size - 4 - raw_key_len
        if audio_len <= 0:
            return b'', file_size

        f.seek(audio_len)
        raw_key_data = f.read(raw_key_len).rstrip(b'\x00')

        decoded_key = derive_key(raw_key_data)
        return decoded_key, audio_len
    except Exception:
        pass
    return b'', file_size


# ============================================================
#  解密协调器
# ============================================================

def _select_cipher(decoded_key: bytes):
    """根据密钥长度选择 cipher"""
    n = len(decoded_key)
    if n > 300:
        return RC4Cipher(decoded_key)
    elif n > 0:
        return MapCipher(decoded_key)
    else:
        return StaticCipher()


def decrypt_file(input_path: str, output_path: str,
                 progress_callback=None) -> bool:
    """
    解密单个文件
    Args:
        input_path: 加密文件路径
        output_path: 解密后输出路径
        progress_callback: callable(percent: int) 进度回调
    Returns:
        成功 True, 失败 False
    """
    try:
        file_size = os.path.getsize(input_path)

        # Step 1: 提取密钥
        decoded_key, audio_len = _extract_key_and_audio_len(input_path)

        # Step 2: 选择 cipher
        cipher = _select_cipher(decoded_key)

        # Step 3: 流式解密
        CHUNK_SIZE = 0x10000  # 64KB
        with open(input_path, 'rb') as fin, open(output_path, 'wb') as fout:
            offset = 0
            remaining = audio_len
            while remaining > 0:
                chunk = min(CHUNK_SIZE, remaining)
                data = bytearray(fin.read(chunk))
                if not data:
                    break
                cipher.decrypt(data, offset)
                fout.write(data)
                offset += len(data)
                remaining -= len(data)

                if progress_callback and file_size > 0:
                    progress_callback(int((offset / audio_len) * 100))

        return True
    except Exception as e:
        raise e


# ============================================================
#  FFmpeg 音频转换
# ============================================================

def find_ffmpeg() -> str:
    """查找 ffmpeg 可执行文件"""
    # 1. 检查 PyInstaller 打包目录
    if getattr(sys, 'frozen', False):
        bundled = os.path.join(sys._MEIPASS, 'ffmpeg', 'ffmpeg.exe')
        if os.path.exists(bundled):
            return bundled

    # 2. 检查同目录
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ffmpeg')
    if os.path.exists(local):
        return local
    local_exe = local + '.exe'
    if os.path.exists(local_exe):
        return local_exe

    # 3. 检查 PATH
    for cmd in ['ffmpeg', 'ffmpeg.exe']:
        if shutil.which(cmd):
            return cmd

    return 'ffmpeg'  # 返回默认值, 让 subprocess 报错


def convert_to_mp3(input_path: str, output_path: str,
                   bitrate: str = '320k') -> tuple:
    """
    使用 ffmpeg 转换为 MP3
    Returns:
        (success: bool, message: str)
    """
    ffmpeg = find_ffmpeg()

    cmd = [
        ffmpeg, '-y', '-i', input_path,
        '-codec:a', 'libmp3lame',
        '-b:a', bitrate,
        '-map_metadata', '0',
        '-id3v2_version', '3',
        output_path
    ]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=600,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
        )
        if result.returncode == 0:
            return True, "转换成功"
        else:
            err = result.stderr.strip().split('\n')[-1] if result.stderr else '未知错误'
            return False, f"ffmpeg 错误: {err}"
    except subprocess.TimeoutExpired:
        return False, "转换超时 (>10分钟)"
    except FileNotFoundError:
        return False, (
            "未找到 ffmpeg!\n\n"
            "请下载 ffmpeg 并放到以下任一位置:\n"
            "1. 本程序同目录\n"
            "2. 系统 PATH 环境变量中\n\n"
            "下载地址: https://ffmpeg.org/download.html"
        )


# ============================================================
#  批量处理 Worker
# ============================================================

class DecryptWorker:
    """后台解密+转换工作线程"""

    def __init__(self):
        self._queue = queue.Queue()
        self._thread = None
        self._running = False
        self._cancelled = False

        # 回调
        self.on_progress = None    # (filename, status, percent)
        self.on_file_done = None   # (filename, result_path)
        self.on_file_error = None  # (filename, error_msg)
        self.on_all_done = None    # (success_count, fail_count)

    def start(self, files: list, output_dir: str,
              convert_mp3: bool = True, bitrate: str = '320k',
              delete_source: bool = False):
        """启动批量处理"""
        if self._running:
            return False

        for f in files:
            self._queue.put(f)

        self._output_dir = output_dir
        self._convert_mp3 = convert_mp3
        self._bitrate = bitrate
        self._delete_source = delete_source
        self._total = len(files)
        self._success = 0
        self._fail = 0
        self._current_file = ''
        self._cancelled = False
        self._running = True

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return True

    def cancel(self):
        """取消处理"""
        self._cancelled = True
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except queue.Empty:
                break

    def _emit_progress(self, status: str, percent: int = 0):
        if self.on_progress:
            self.on_progress(self._current_file, status, percent)

    def _run(self):
        while not self._queue.empty() and not self._cancelled:
            filepath = self._queue.get()
            self._current_file = os.path.basename(filepath)
            ext = os.path.splitext(filepath)[1].lower()

            try:
                # Phase 1: 解密
                self._emit_progress('解密中...')
                base_name = os.path.splitext(os.path.basename(filepath))[0]
                orig_ext = QMC_EXT_MAP.get(ext, '.bin')
                temp_path = os.path.join(self._output_dir, base_name + '_dec' + orig_ext)

                decrypt_file(filepath, temp_path,
                             progress_callback=lambda p: self._emit_progress(f'解密中... {p}%'))

                if self._cancelled:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                    break

                # Phase 2: 转 MP3
                if self._convert_mp3:
                    self._emit_progress('转换 MP3...')
                    mp3_path = os.path.join(self._output_dir, base_name + '.mp3')
                    success, msg = convert_to_mp3(temp_path, mp3_path, self._bitrate)

                    # 清理临时文件
                    try:
                        os.remove(temp_path)
                    except OSError:
                        pass

                    if success:
                        # 可选: 删除源文件
                        if self._delete_source:
                            try:
                                os.remove(filepath)
                            except OSError:
                                pass
                        self._success += 1
                        if self.on_file_done:
                            self.on_file_done(self._current_file, mp3_path)
                    else:
                        self._fail += 1
                        if self.on_file_error:
                            self.on_file_error(self._current_file, msg)
                else:
                    # 不解码为 MP3, 直接保留解密后的文件
                    final_path = os.path.join(self._output_dir, base_name + orig_ext)
                    if temp_path != final_path:
                        shutil.move(temp_path, final_path)
                    if self._delete_source:
                        try:
                            os.remove(filepath)
                        except OSError:
                            pass
                    self._success += 1
                    if self.on_file_done:
                        self.on_file_done(self._current_file, final_path)

            except Exception as e:
                self._fail += 1
                if self.on_file_error:
                    self.on_file_error(self._current_file, str(e))

            self._queue.task_done()

        self._running = False
        if self.on_all_done:
            self.on_all_done(self._success, self._fail)


# ============================================================
#  GUI (tkinter)
# ============================================================

class QQMusicDecryptGUI:
    """主 GUI 窗口"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title('QQ音乐解密工具 v1.0')
        self.root.geometry('750x560')
        self.root.resizable(True, True)
        self.root.minsize(600, 450)

        # 样式
        self._setup_style()

        # Worker
        self._worker = DecryptWorker()
        self._worker.on_progress = self._on_worker_progress
        self._worker.on_file_done = self._on_worker_file_done
        self._worker.on_file_error = self._on_worker_file_error
        self._worker.on_all_done = self._on_worker_all_done

        # 文件列表
        self._files: dict = {}  # {filepath: {'name':, 'ext':, 'size':, 'status':}}

        # 构建界面
        self._build_ui()

        # 窗口关闭事件
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)

    def _setup_style(self):
        """设置 tkinter 样式"""
        style = ttk.Style()
        style.theme_use('clam')

        # 自定义颜色
        self.COLOR_BG = '#f5f5f5'
        self.COLOR_FG = '#333333'
        self.COLOR_ACCENT = '#1a73e8'
        self.COLOR_SUCCESS = '#0d904f'
        self.COLOR_ERROR = '#d93025'

        self.root.configure(bg=self.COLOR_BG)

        style.configure('Title.TLabel', font=('Microsoft YaHei UI', 14, 'bold'),
                        foreground=self.COLOR_FG, background=self.COLOR_BG)
        style.configure('Status.TLabel', font=('Microsoft YaHei UI', 9),
                        foreground='#666', background=self.COLOR_BG)
        style.configure('Accent.TButton', font=('Microsoft YaHei UI', 9),
                        background=self.COLOR_ACCENT)
        style.configure('TButton', font=('Microsoft YaHei UI', 9), padding=6)
        style.configure('TLabel', font=('Microsoft YaHei UI', 9),
                        background=self.COLOR_BG)

    def _build_ui(self):
        """构建 GUI 界面"""
        # === 顶部标题栏 ===
        title_frame = ttk.Frame(self.root)
        title_frame.pack(fill='x', padx=16, pady=(12, 8))

        ttk.Label(title_frame, text='🎵 QQ 音乐解密工具', style='Title.TLabel').pack(side='left')
        ttk.Label(title_frame, text='支持 .qmc0/.qmc3/.qmcflac/.mflac/.mgg 等格式',
                  style='Status.TLabel').pack(side='left', padx=(12, 0))

        # === 选择按钮 ===
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill='x', padx=16, pady=(0, 8))

        ttk.Button(btn_frame, text='📁 选择文件', command=self._select_files).pack(side='left', padx=(0, 8))
        ttk.Button(btn_frame, text='📂 选择文件夹', command=self._select_folder).pack(side='left')
        ttk.Button(btn_frame, text='🗑 清空列表', command=self._clear_files).pack(side='right')

        # === 文件列表 ===
        list_frame = ttk.Frame(self.root)
        list_frame.pack(fill='both', expand=True, padx=16, pady=(0, 8))

        columns = ('filename', 'ext', 'size', 'status')
        self._tree = ttk.Treeview(list_frame, columns=columns, show='headings',
                                  selectmode='extended', height=10)

        self._tree.heading('filename', text='文件名')
        self._tree.heading('ext', text='格式')
        self._tree.heading('size', text='大小')
        self._tree.heading('status', text='状态')

        self._tree.column('filename', width=300, minwidth=150)
        self._tree.column('ext', width=80, minwidth=60)
        self._tree.column('size', width=100, minwidth=70)
        self._tree.column('status', width=150, minwidth=100)

        # 滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self._tree.yview)
        self._tree.configure(yscrollcommand=scrollbar.set)

        self._tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # 右键菜单
        self._tree_menu = tk.Menu(self.root, tearoff=0)
        self._tree_menu.add_command(label='移除选中', command=self._remove_selected)
        self._tree.bind('<Button-3>', self._on_tree_right_click)
        self._tree.bind('<Delete>', lambda e: self._remove_selected())

        # === 设置区域 ===
        settings_frame = ttk.LabelFrame(self.root, text='设置')
        settings_frame.pack(fill='x', padx=16, pady=(0, 8))

        # 输出目录
        out_row = ttk.Frame(settings_frame)
        out_row.pack(fill='x', padx=12, pady=(8, 4))
        ttk.Label(out_row, text='输出目录:').pack(side='left')
        self._output_var = tk.StringVar(value=os.path.expanduser('~/Desktop/QQMusicDecrypted'))
        ttk.Entry(out_row, textvariable=self._output_var, width=50).pack(side='left', padx=(6, 6), fill='x', expand=True)
        ttk.Button(out_row, text='浏览...', command=self._browse_output).pack(side='right')

        # 选项行
        opt_row = ttk.Frame(settings_frame)
        opt_row.pack(fill='x', padx=12, pady=(0, 8))

        self._mp3_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt_row, text='解密后转换为 MP3', variable=self._mp3_var,
                        command=self._on_mp3_toggle).pack(side='left')

        ttk.Label(opt_row, text='  比特率:').pack(side='left')
        self._bitrate_var = tk.StringVar(value='320k')
        self._bitrate_combo = ttk.Combobox(opt_row, textvariable=self._bitrate_var,
                                           values=['128k', '192k', '256k', '320k'],
                                           state='readonly', width=6)
        self._bitrate_combo.pack(side='left', padx=(4, 16))

        self._delete_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt_row, text='成功后删除原文件 (⚠ 不可逆)',
                        variable=self._delete_var).pack(side='left')

        # === 进度条 ===
        self._progress_var = tk.IntVar(value=0)
        self._progress_bar = ttk.Progressbar(self.root, variable=self._progress_var,
                                             maximum=100, mode='determinate')
        self._progress_bar.pack(fill='x', padx=16, pady=(0, 4))

        self._progress_label = ttk.Label(self.root, text='就绪', style='Status.TLabel')
        self._progress_label.pack(padx=16, anchor='w')

        # === 控制按钮 ===
        ctrl_frame = ttk.Frame(self.root)
        ctrl_frame.pack(fill='x', padx=16, pady=(4, 12))

        self._start_btn = ttk.Button(ctrl_frame, text='▶  开始处理', command=self._start_processing)
        self._start_btn.pack(side='left', padx=(0, 8))

        self._stop_btn = ttk.Button(ctrl_frame, text='⏹ 停止', command=self._stop_processing, state='disabled')
        self._stop_btn.pack(side='left', padx=(0, 8))

        ttk.Button(ctrl_frame, text='ℹ 关于', command=self._show_about).pack(side='right')

    # ---- 文件操作 ----

    def _add_files(self, paths: list):
        """添加文件到列表"""
        added = 0
        for p in paths:
            p = os.path.abspath(p)
            if not os.path.isfile(p):
                continue
            ext = os.path.splitext(p)[1].lower()
            if ext not in QMC_EXT_MAP:
                continue
            if p in self._files:
                continue

            size = os.path.getsize(p)
            if size < 1024:
                size_str = f'{size} B'
            elif size < 1024 * 1024:
                size_str = f'{size / 1024:.1f} KB'
            else:
                size_str = f'{size / (1024 * 1024):.1f} MB'

            self._files[p] = {
                'name': os.path.basename(p),
                'ext': ext,
                'size': size_str,
                'status': '待处理',
            }
            self._tree.insert('', 'end', iid=p, values=(
                os.path.basename(p), ext, size_str, '待处理'
            ))
            added += 1

        if added > 0:
            self._set_status(f'已添加 {added} 个文件, 共 {len(self._files)} 个')

    def _select_files(self):
        """选择文件对话框"""
        exts = [('QQ音乐加密文件', '*.qmc0;*.qmc3;*.qmc2;*.qmc4;*.qmc6;*.qmc8;'
                 '*.qmcflac;*.qmcogg;*.mflac;*.mflac0;*.mgg;*.mgg1;*.mggl;*.tkm'),
                ('所有文件', '*.*')]
        paths = filedialog.askopenfilenames(title='选择 QQ 音乐加密文件', filetypes=exts)
        if paths:
            self._add_files(paths)

    def _select_folder(self):
        """选择文件夹"""
        folder = filedialog.askdirectory(title='选择包含加密文件的文件夹')
        if not folder:
            return

        paths = []
        for root, dirs, files in os.walk(folder):
            # 跳过 QQ 音乐缓存目录
            dirs[:] = [d for d in dirs if d not in ('Cache', 'cache')]
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in QMC_EXT_MAP:
                    paths.append(os.path.join(root, f))

        if paths:
            self._add_files(paths)
        else:
            messagebox.showinfo('提示', '所选文件夹中未找到 QQ 音乐加密文件。')

    def _clear_files(self):
        """清空文件列表"""
        self._files.clear()
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._set_status('列表已清空')

    def _remove_selected(self):
        """移除选中的文件"""
        for iid in self._tree.selection():
            self._tree.delete(iid)
            self._files.pop(iid, None)

    def _on_tree_right_click(self, event):
        """右键菜单"""
        item = self._tree.identify_row(event.y)
        if item:
            self._tree.selection_set(item)
            self._tree_menu.post(event.x_root, event.y_root)

    def _browse_output(self):
        """选择输出目录"""
        folder = filedialog.askdirectory(title='选择输出目录')
        if folder:
            self._output_var.set(folder)

    def _on_mp3_toggle(self):
        """MP3 开关变化"""
        state = 'readonly' if self._mp3_var.get() else 'disabled'
        self._bitrate_combo.configure(state=state)

    # ---- 处理控制 ----

    def _start_processing(self):
        """开始批量处理"""
        if not self._files:
            messagebox.showwarning('提示', '请先添加要解密的文件。')
            return

        output_dir = self._output_var.get()
        if not output_dir:
            messagebox.showwarning('提示', '请指定输出目录。')
            return

        # 创建输出目录
        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError as e:
            messagebox.showerror('错误', f'无法创建输出目录:\n{e}')
            return

        # 重置所有状态
        for p in self._files:
            self._files[p]['status'] = '待处理'
            self._tree.set(p, 'status', '待处理')

        self._progress_var.set(0)
        self._success_count = 0
        self._fail_count = 0

        # 启动 Worker
        self._worker.start(
            files=list(self._files.keys()),
            output_dir=output_dir,
            convert_mp3=self._mp3_var.get(),
            bitrate=self._bitrate_var.get(),
            delete_source=self._delete_var.get(),
        )

        # 更新 UI 状态
        self._start_btn.configure(state='disabled')
        self._stop_btn.configure(state='normal')
        self._set_status('处理中...')

    def _stop_processing(self):
        """停止处理"""
        self._worker.cancel()
        self._set_status('已停止')
        self._start_btn.configure(state='normal')
        self._stop_btn.configure(state='disabled')
        self._progress_var.set(0)

    # ---- Worker 回调 ----

    def _on_worker_progress(self, filename: str, status: str, percent: int = 0):
        """进度更新"""
        self.root.after(0, lambda: self._update_progress(filename, status, percent))

    def _update_progress(self, filename, status, percent):
        """在主线程更新进度"""
        for p, info in self._files.items():
            if info['name'] == filename:
                display_status = status
                info['status'] = display_status
                self._tree.set(p, 'status', display_status)
                break

        total = len(self._files)
        done = sum(1 for f in self._files.values() if f['status'] in ('✅ 完成', '❌ 失败'))
        if total > 0:
            self._progress_var.set(int((done / total) * 100))
        self._progress_label.configure(text=f'{filename}: {status}')

    def _on_worker_file_done(self, filename: str, result_path: str):
        """单个文件完成"""
        self.root.after(0, lambda: self._file_done(filename, result_path))

    def _file_done(self, filename, result_path):
        for p, info in self._files.items():
            if info['name'] == filename:
                info['status'] = '✅ 完成'
                self._tree.set(p, 'status', '✅ 完成')
                break

    def _on_worker_file_error(self, filename: str, error_msg: str):
        """单个文件失败"""
        self.root.after(0, lambda: self._file_error(filename, error_msg))

    def _file_error(self, filename, error_msg):
        for p, info in self._files.items():
            if info['name'] == filename:
                info['status'] = '❌ 失败'
                self._tree.set(p, 'status', '❌ 失败')
                break

    def _on_worker_all_done(self, success: int, fail: int):
        """全部完成"""
        self.root.after(0, lambda: self._all_done(success, fail))

    def _all_done(self, success, fail):
        self._start_btn.configure(state='normal')
        self._stop_btn.configure(state='disabled')
        self._progress_var.set(100)
        self._set_status(f'完成! 成功 {success} 个, 失败 {fail} 个')

        # 播放系统提示音 (Windows)
        if sys.platform == 'win32':
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONINFORMATION)
            except Exception:
                pass

        if fail > 0:
            messagebox.showinfo('处理完成',
                                f'成功: {success} 个\n失败: {fail} 个\n\n'
                                f'输出目录: {self._output_var.get()}')
        else:
            self._set_status(f'✅ 全部完成! 成功 {success} 个, 输出目录: {self._output_var.get()}')

    def _set_status(self, text: str):
        """设置进度标签文本"""
        self._progress_label.configure(text=text)

    def _show_about(self):
        """关于对话框"""
        messagebox.showinfo('关于 - QQ音乐解密工具',
                            'QQ音乐加密文件解密 + MP3 转换工具\n\n'
                            '版本: 1.0\n\n'
                            '支持格式:\n'
                            '• .qmc0/.qmc3/.qmcflac/.qmcogg (QMCv1)\n'
                            '• .mflac/.mgg (QMCv2)\n'
                            '• .tkm (旧版)\n\n'
                            '解密算法参考 unlock-music 开源项目\n'
                            '音频转换依赖 FFmpeg\n\n'
                            '⚠ 仅供个人合法拥有的音乐文件使用\n'
                            '请遵守当地版权法规')

    def _on_close(self):
        """关闭窗口"""
        if self._worker._running:
            if messagebox.askyesno('确认', '正在处理中, 确定要退出吗?'):
                self._worker.cancel()
            else:
                return
        self.root.destroy()

    def run(self):
        """启动 GUI"""
        self.root.mainloop()


# ============================================================
#  CLI 模式
# ============================================================

def run_cli(input_dir: str, output_dir: str = None,
            convert_mp3: bool = True, bitrate: str = '320k'):
    """命令行模式"""
    input_path = Path(input_dir)
    if not input_path.exists():
        print(f'❌ 路径不存在: {input_dir}')
        sys.exit(1)

    # 收集文件
    if input_path.is_file():
        files = [str(input_path)]
    else:
        files = []
        for ext in QMC_EXT_MAP:
            files.extend(str(p) for p in input_path.rglob(f'*{ext}'))

    if not files:
        print('❌ 未找到任何 QQ 音乐加密文件')
        sys.exit(1)

    # 输出目录
    if not output_dir:
        output_dir = str(input_path.parent if input_path.is_file() else input_path / 'Decrypted')
    os.makedirs(output_dir, exist_ok=True)

    print(f'📁 找到 {len(files)} 个加密文件')
    print(f'📂 输出目录: {output_dir}')
    print()

    success = 0
    fail = 0

    for i, filepath in enumerate(files, 1):
        filename = os.path.basename(filepath)
        base = os.path.splitext(filename)[0]
        ext = os.path.splitext(filename)[1].lower()
        orig_ext = QMC_EXT_MAP.get(ext, '.bin')

        print(f'[{i}/{len(files)}] {filename}', end=' ')

        try:
            # 解密
            temp_path = os.path.join(output_dir, base + '_dec' + orig_ext)
            decrypt_file(filepath, temp_path)

            # 转 MP3
            if convert_mp3:
                mp3_path = os.path.join(output_dir, base + '.mp3')
                ok, msg = convert_to_mp3(temp_path, mp3_path, bitrate)
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

                if ok:
                    print('→ ✅', mp3_path)
                    success += 1
                else:
                    print(f'→ ❌ {msg}')
                    fail += 1
            else:
                final_path = os.path.join(output_dir, base + orig_ext)
                if temp_path != final_path:
                    shutil.move(temp_path, final_path)
                print('→ ✅', final_path)
                success += 1

        except Exception as e:
            print(f'→ ❌ {e}')
            fail += 1

    print()
    print(f'✅ 完成! 成功 {success}, 失败 {fail}')
    print(f'📂 输出目录: {output_dir}')


# ============================================================
#  入口
# ============================================================

def main():
    """程序入口"""
    if '--cli' in sys.argv or '-c' in sys.argv:
        # CLI 模式
        import argparse
        parser = argparse.ArgumentParser(description='QQ音乐加密文件解密工具')
        parser.add_argument('--cli', '-c', action='store_true', help='命令行模式')
        parser.add_argument('input', nargs='?', help='输入文件或目录')
        parser.add_argument('--output', '-o', help='输出目录')
        parser.add_argument('--no-mp3', action='store_true', help='不转换为 MP3 (保留原始格式)')
        parser.add_argument('--bitrate', '-b', default='320k',
                            choices=['128k', '192k', '256k', '320k'], help='MP3 比特率')
        args = parser.parse_args()

        if not args.input:
            parser.print_help()
            sys.exit(1)

        run_cli(args.input, args.output, not args.no_mp3, args.bitrate)
    else:
        # GUI 模式
        if not HAS_TK:
            print('❌ 未找到 tkinter, 请使用 CLI 模式: python qqmusic_decrypt.py --cli <目录>')
            sys.exit(1)
        gui = QQMusicDecryptGUI()
        gui.run()


if __name__ == '__main__':
    main()
