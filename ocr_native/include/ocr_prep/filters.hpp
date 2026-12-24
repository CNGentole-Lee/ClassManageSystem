// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#pragma once

#include "image.hpp"

namespace ocr_prep {

/// 擦除长横线（表格线），只擦连续黑段足够长的部分，保留横穿横线的竖直笔画。
Image remove_rules(const Image& src, int width, int height);

/// 局部对比度增强（积分图加速的邻域归一化，轻量 CLAHE 近似）。
Image local_contrast(const Image& src, int width, int height,
                     int radius = 18, double gain = 1.5);

/// 局部自适应二值化（Sauvola 简化版，对光照不均与纸背透字更稳）。
Image adaptive_binarize(const Image& src, int width, int height, int radius = 24);

/// 双线性 2x 放大：手写小字放大后识别更稳。
Image upscale2x(const Image& src, int width, int height);

}  // namespace ocr_prep
