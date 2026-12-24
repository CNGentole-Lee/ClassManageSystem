// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/geometry.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace ocr_prep {
namespace {

constexpr double kPi = 3.14159265358979323846;

uint8_t sample(const Image& img, int w, int h, int x, int y, uint8_t fallback) {
    if (x < 0 || y < 0 || x >= w || y >= h) return fallback;
    return img[static_cast<size_t>(y) * w + x];
}

/// 行投影的「聚集度」：文本行越水平，墨水越集中在少数几行，分数越高。
double projection_score(const Image& img, int w, int h) {
    if (w <= 0 || h <= 0) return 0.0;
    std::vector<int> rows(h, 0);
    for (int y = 0; y < h; ++y) {
        const size_t base = static_cast<size_t>(y) * w;
        int ink = 0;
        for (int x = 0; x < w; ++x) {
            if (img[base + x] < 160) ++ink;
        }
        rows[y] = ink;
    }
    double sum = 0.0, sq = 0.0;
    for (int v : rows) {
        sum += v;
        sq += static_cast<double>(v) * v;
    }
    return sq - sum * sum / h;
}

/// 2x 下采样后做角度搜索，抑制噪点并加速。
Image downsample2(const Image& src, int w, int h, int& ow, int& oh) {
    ow = std::max(1, w / 2);
    oh = std::max(1, h / 2);
    Image out(static_cast<size_t>(ow) * oh, 255);
    for (int y = 0; y < oh; ++y) {
        for (int x = 0; x < ow; ++x) {
            int acc = 0, cnt = 0;
            for (int dy = 0; dy < 2; ++dy) {
                const int sy = y * 2 + dy;
                if (sy >= h) continue;
                for (int dx = 0; dx < 2; ++dx) {
                    const int sx = x * 2 + dx;
                    if (sx >= w) continue;
                    acc += src[static_cast<size_t>(sy) * w + sx];
                    ++cnt;
                }
            }
            out[static_cast<size_t>(y) * ow + x] = cnt ? static_cast<uint8_t>(acc / cnt) : 255;
        }
    }
    return out;
}

}  // namespace

Image rotate(const Image& src, int w, int h, double angle_deg) {
    if (w <= 0 || h <= 0 || src.empty()) return src;
    if (std::abs(angle_deg) < 0.05) return src;
    Image out(static_cast<size_t>(w) * h, 255);
    const double rad = angle_deg * kPi / 180.0;
    const double c = std::cos(rad), s = std::sin(rad);
    const double cx = (w - 1) / 2.0, cy = (h - 1) / 2.0;
    for (int y = 0; y < h; ++y) {
        const double dy = y - cy;
        for (int x = 0; x < w; ++x) {
            const double dx = x - cx;
            // 反向映射：目标像素 (x,y) 对应源像素 (sx,sy)
            const double sx = c * dx + s * dy + cx;
            const double sy = -s * dx + c * dy + cy;
            const int x0 = static_cast<int>(std::floor(sx));
            const int y0 = static_cast<int>(std::floor(sy));
            const double fx = sx - x0, fy = sy - y0;
            const double v00 = sample(src, w, h, x0, y0, 255);
            const double v10 = sample(src, w, h, x0 + 1, y0, 255);
            const double v01 = sample(src, w, h, x0, y0 + 1, 255);
            const double v11 = sample(src, w, h, x0 + 1, y0 + 1, 255);
            const double top = v00 * (1 - fx) + v10 * fx;
            const double bot = v01 * (1 - fx) + v11 * fx;
            out[static_cast<size_t>(y) * w + x] =
                static_cast<uint8_t>(std::clamp(top * (1 - fy) + bot * fy, 0.0, 255.0));
        }
    }
    return out;
}

double estimate_skew(const Image& src, int w, int h, double max_angle) {
    if (w < 16 || h < 16 || src.empty()) return 0.0;
    int sw = 0, sh = 0;
    const Image small = downsample2(src, w, h, sw, sh);
    const double baseline = projection_score(small, sw, sh);
    double best_angle = 0.0;
    double best_score = baseline;
    for (double a = -max_angle; a <= max_angle + 1e-6; a += 0.5) {
        if (std::abs(a) < 0.05) continue;
        const Image cand = rotate(small, sw, sh, -a);
        const double score = projection_score(cand, sw, sh);
        if (score > best_score) {
            best_score = score;
            best_angle = a;
        }
    }
    return best_angle;
}

Image deskew(const Image& src, int w, int h, double max_angle) {
    const double angle = estimate_skew(src, w, h, max_angle);
    return rotate(src, w, h, -angle);
}

}  // namespace ocr_prep
