// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/filters.hpp"
#include "ocr_prep/integral.hpp"

#include <algorithm>
#include <cmath>

namespace ocr_prep {
namespace {

inline uint8_t clamp8(double v) {
    return static_cast<uint8_t>(std::max(0.0, std::min(255.0, v)));
}

}  // namespace

Image remove_rules(const Image& src, int w, int h) {
    Image out = src;
    const int min_run = std::max(24, w / 5);
    auto erase_run = [&](int y, int x0, int x1) {
        for (int dy = -1; dy <= 1; ++dy) {
            int yy = y + dy;
            if (yy < 0 || yy >= h) continue;
            for (int x = x0; x <= x1; ++x) {
                out[static_cast<size_t>(yy) * w + x] = 255;
            }
        }
    };
    for (int y = 1; y < h - 1; ++y) {
        int run = 0, start = -1;
        for (int x = 0; x <= w; ++x) {
            bool dark = (x < w) && (src[static_cast<size_t>(y) * w + x] < 140);
            if (dark) {
                if (run == 0) start = x;
                ++run;
            } else {
                if (run >= min_run) erase_run(y, start, x - 1);
                run = 0;
                start = -1;
            }
        }
    }
    return out;
}

Image local_contrast(const Image& src, int w, int h, int radius, double gain) {
    Integral integral(src, w, h);
    Image out(src.size());
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            uint64_t n = static_cast<uint64_t>((2 * radius + 1) * (2 * radius + 1));
            double mean = static_cast<double>(
                integral.rect(x - radius, y - radius, x + radius + 1, y + radius + 1)) / n;
            double v = src[static_cast<size_t>(y) * w + x];
            out[static_cast<size_t>(y) * w + x] =
                clamp8(128.0 + (v - mean) * gain + (v - 128.0) * 0.35);
        }
    }
    return out;
}

Image adaptive_binarize(const Image& src, int w, int h, int radius) {
    Integral integral(src, w, h);
    Image out(src.size());
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            uint64_t n = static_cast<uint64_t>((2 * radius + 1) * (2 * radius + 1));
            double mean = static_cast<double>(
                integral.rect(x - radius, y - radius, x + radius + 1, y + radius + 1)) / n;
            double v = src[static_cast<size_t>(y) * w + x];
            out[static_cast<size_t>(y) * w + x] = (v < mean - 10.0) ? 0 : 255;
        }
    }
    return out;
}

Image upscale2x(const Image& src, int w, int h) {
    int nw = w * 2, nh = h * 2;
    Image out(static_cast<size_t>(nw) * nh);
    auto at = [&](int x, int y) -> double {
        return src[static_cast<size_t>(std::max(0, std::min(h - 1, y))) * w +
                   std::max(0, std::min(w - 1, x))];
    };
    for (int y = 0; y < nh; ++y) {
        double sy = (y + 0.5) * 0.5 - 0.5;
        int y0 = static_cast<int>(std::floor(sy));
        double fy = sy - y0;
        for (int x = 0; x < nw; ++x) {
            double sx = (x + 0.5) * 0.5 - 0.5;
            int x0 = static_cast<int>(std::floor(sx));
            double fx = sx - x0;
            double v = at(x0, y0) * (1 - fx) * (1 - fy)
                     + at(x0 + 1, y0) * fx * (1 - fy)
                     + at(x0, y0 + 1) * (1 - fx) * fy
                     + at(x0 + 1, y0 + 1) * fx * fy;
            out[static_cast<size_t>(y) * nw + x] = clamp8(v);
        }
    }
    return out;
}

}  // namespace ocr_prep
