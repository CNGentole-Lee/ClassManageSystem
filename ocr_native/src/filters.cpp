// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/filters.hpp"
#include "ocr_prep/integral.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <utility>
#include <vector>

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

Image split_wide_blobs(const Image& src, int w, int h) {
    if (w < 8 || h < 8 || src.empty()) return src;
    const size_t total = static_cast<size_t>(w) * h;
    std::vector<uint8_t> ink(total, 0);
    for (size_t i = 0; i < total; ++i) ink[i] = src[i] < 160 ? 1 : 0;

    struct Box { int x0, x1, y0, y1, area; };
    std::vector<Box> boxes;
    std::vector<int> widths, heights;
    std::vector<uint8_t> seen(total, 0);
    std::vector<int> stack;
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            const size_t start = static_cast<size_t>(y) * w + x;
            if (!ink[start] || seen[start]) continue;
            seen[start] = 1;
            stack.clear();
            stack.push_back(static_cast<int>(start));
            int x0 = x, x1 = x, y0 = y, y1 = y, area = 0;
            while (!stack.empty()) {
                const int cur = stack.back();
                stack.pop_back();
                const int cx = cur % w, cy = cur / w;
                ++area;
                x0 = std::min(x0, cx);
                x1 = std::max(x1, cx);
                y0 = std::min(y0, cy);
                y1 = std::max(y1, cy);
                for (int dy = -1; dy <= 1; ++dy) {
                    for (int dx = -1; dx <= 1; ++dx) {
                        const int nx = cx + dx, ny = cy + dy;
                        if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
                        const size_t ni = static_cast<size_t>(ny) * w + nx;
                        if (ink[ni] && !seen[ni]) {
                            seen[ni] = 1;
                            stack.push_back(static_cast<int>(ni));
                        }
                    }
                }
            }
            const int bw = x1 - x0 + 1, bh = y1 - y0 + 1;
            if (area >= 12 && bh >= 8 && bw <= w && bh <= h / 2
                && area < static_cast<int>(total / 4)) {
                boxes.push_back({x0, x1, y0, y1, area});
                if (bw >= 8 && bw <= 160 && bh >= 8 && bh <= 160) {
                    widths.push_back(bw);
                    heights.push_back(bh);
                }
            }
        }
    }
    if (widths.size() < 5) return src;
    std::nth_element(widths.begin(), widths.begin() + widths.size() / 2, widths.end());
    std::nth_element(heights.begin(), heights.begin() + heights.size() / 2, heights.end());
    const int mw = widths[widths.size() / 2];
    const int mh = heights[heights.size() / 2];
    Image out = src;
    int cuts = 0;
    for (const auto& b : boxes) {
        const int bw = b.x1 - b.x0 + 1, bh = b.y1 - b.y0 + 1;
        if (bw <= static_cast<int>(2.4 * mw) || bh > static_cast<int>(2.2 * mh)) continue;
        const int lo = b.x0 + bw / 4, hi = b.x1 - bw / 4;
        std::vector<int> cols;
        int best_ink = 1 << 30, max_ink = 0;
        for (int x = lo; x <= hi; ++x) {
            int col = 0;
            for (int y = b.y0; y <= b.y1; ++y) col += ink[static_cast<size_t>(y) * w + x];
            cols.push_back(col);
            max_ink = std::max(max_ink, col);
            best_ink = std::min(best_ink, col);
        }
        // 取最低墨量平台的中点，避免切在粘连谷的边缘
        int sum_x = 0, cnt_x = 0;
        for (size_t i = 0; i < cols.size(); ++i) {
            if (cols[i] == best_ink) { sum_x += lo + static_cast<int>(i); ++cnt_x; }
        }
        const int best_x = cnt_x ? sum_x / cnt_x : -1;
        if (best_x < 0 || max_ink == 0 || best_ink > max_ink * 0.35) continue;
        for (int y = b.y0; y <= b.y1; ++y) {
            for (int dx = -1; dx <= 1; ++dx) {
                const int xx = best_x + dx;
                if (xx >= 0 && xx < w) out[static_cast<size_t>(y) * w + xx] = 255;
            }
        }
        ++cuts;
        if (cuts >= 64) break;
    }
    return out;
}

}  // namespace ocr_prep
