// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#pragma once

#include "image.hpp"

#include <string>
#include <vector>

namespace ocr_prep {

struct Pass {
    std::string name;   // "pass0" / "pass1" / "pass2"
    Image data;
    int width;
    int height;
};

/// 由原始灰度图生成多份增强图；新增算法只需在这里追加一条管线。
std::vector<Pass> build_passes(const Image& raw, int width, int height);

}  // namespace ocr_prep
