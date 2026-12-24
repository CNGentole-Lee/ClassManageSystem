// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/integral.hpp"

#include <algorithm>

namespace ocr_prep {

Integral::Integral(const Image& img, int width, int height)
    : w_(width), h_(height), sum_(static_cast<size_t>(width + 1) * (height + 1), 0) {
    for (int y = 0; y < height; ++y) {
        uint64_t row = 0;
        for (int x = 0; x < width; ++x) {
            row += img[static_cast<size_t>(y) * width + x];
            sum_[static_cast<size_t>(y + 1) * (width + 1) + (x + 1)] =
                sum_[static_cast<size_t>(y) * (width + 1) + (x + 1)] + row;
        }
    }
}

uint64_t Integral::rect(int x0, int y0, int x1, int y1) const {
    x0 = std::max(0, std::min(x0, w_));
    y0 = std::max(0, std::min(y0, h_));
    x1 = std::max(0, std::min(x1, w_));
    y1 = std::max(0, std::min(y1, h_));
    return sum_[static_cast<size_t>(y1) * (w_ + 1) + x1]
         - sum_[static_cast<size_t>(y0) * (w_ + 1) + x1]
         - sum_[static_cast<size_t>(y1) * (w_ + 1) + x0]
         + sum_[static_cast<size_t>(y0) * (w_ + 1) + x0];
}

}  // namespace ocr_prep
