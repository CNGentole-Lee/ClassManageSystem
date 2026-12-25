// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace ocr_mnn {

/// 低内存灰度解码：JPEG 用 libjpeg DCT 缩放直接解到目标宽度，
/// 避免 ImageIO 全分辨率解码的 50MB 峰值；非 JPEG 回退系统解码器。
bool decode_gray_fast(const std::string& path, int target_width,
                      int& width, int& height, std::vector<uint8_t>& gray);

/// 平台回退解码（非 JPEG），由 macOS/Windows 适配文件提供。
bool decode_gray_fallback(const std::string& path, int max_width,
                          int& width, int& height, std::vector<uint8_t>& gray);

}  // namespace ocr_mnn
