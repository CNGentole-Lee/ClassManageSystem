// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#pragma once

#include "image.hpp"

#include <cstdint>
#include <vector>

namespace ocr_prep {

/// 二维前缀和：O(1) 求任意矩形区域亮度之和，用于局部对比度与自适应二值化。
class Integral {
public:
    Integral(const Image& img, int width, int height);
    uint64_t rect(int x0, int y0, int x1, int y1) const;

private:
    int w_, h_;
    std::vector<uint64_t> sum_;
};

}  // namespace ocr_prep
