// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace ocr_prep {

using Image = std::vector<uint8_t>;

/// 读取 8-bit 灰度 PGM (P5)。成功返回 true。
bool read_pgm(const std::string& path, int& width, int& height, Image& data);

/// 写入 8-bit 灰度 PGM (P5)。成功返回 true。
bool write_pgm(const std::string& path, int width, int height, const Image& data);

}  // namespace ocr_prep
