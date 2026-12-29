// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#include "pipeline.hpp"

#include "image_decode_fast.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace ocr_mnn {
namespace {

struct Row { int y0, y1; };
struct Band { int y0, y1, group; };

inline uint8_t bit_at(const uint8_t* bits, int stride, int x, int y) {
    return (bits[(size_t)y * (size_t)stride + (x >> 3)] >> (7 - (x & 7))) & 1u;
}
inline void bit_set(uint8_t* bits, int stride, int x, int y, int v) {
    uint8_t& b = bits[(size_t)y * (size_t)stride + (x >> 3)];
    const uint8_t m = static_cast<uint8_t>(0x80 >> (x & 7));
    if (v) b |= m; else b &= static_cast<uint8_t>(~m);
}
inline void bit_clear_row(uint8_t* bits, int stride, int y) {
    std::memset(&bits[(size_t)y * (size_t)stride], 0, (size_t)stride);
}

// 灰度页：分位二值 + 长横线去除，输出 1bpp 位图（与离线原型 proto_mnn.preprocess 对齐）。
void preprocess(uint8_t* gray, int w, int h, std::vector<uint8_t>& bits, int& stride) {
    stride = (w + 7) >> 3;
    // 1) 整行偏暗（浅色横线）先抹掉 ±2 行（直接在灰度页上操作，免 1MB 拷贝）
    for (int y = 0; y < h; ++y) {
        int dark = 0;
        const uint8_t* row = &gray[(size_t)y * w];
        for (int x = 0; x < w; ++x) if (row[x] < 215) ++dark;
        if (dark > w * 45 / 100) {
            for (int dy = -2; dy <= 2; ++dy) {
                const int yy = y + dy;
                if (yy >= 0 && yy < h) std::memset(&gray[(size_t)yy * w], 255, (size_t)w);
            }
        }
    }
    // 2) 5% 分位阈值 + 纸面峰值上限
    int hist[256] = {};
    for (size_t i = 0; i < (size_t)w * (size_t)h; ++i) ++hist[gray[i]];
    const long target = (long)w * (long)h * 5 / 100;
    long acc = 0;
    int th = 192;
    for (int t = 0; t < 256; ++t) { acc += hist[t]; if (acc >= target) { th = t; break; } }
    int paper = 255;
    for (int t = 255; t >= 128; --t) if (hist[t] > 0) { paper = t; break; }
    if (th > paper - 24) th = paper - 24;
    if (th < 70) th = 70;

    bits.assign((size_t)stride * (size_t)h, 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x)
            if (gray[(size_t)y * w + x] <= th) bit_set(bits.data(), stride, x, y, 1);

    // 3) 形态学长横线去除：连续墨迹 >= w/8 的行视为横线，清 ±1 行；清右侧装订边与上下边
    const int min_run = std::max(40, w / 8);
    std::vector<uint8_t> kill((size_t)h, 0);
    for (int y = 0; y < h; ++y) {
        int run = 0, max_run = 0;
        for (int x = 0; x < w; ++x) {
            if (bit_at(bits.data(), stride, x, y)) { if (++run > max_run) max_run = run; }
            else run = 0;
        }
        if (max_run >= min_run) kill[(size_t)y] = 1;
    }
    for (int y = 0; y < h; ++y) {
        if (kill[(size_t)y]) {
            for (int dy = -1; dy <= 1; ++dy) {
                const int yy = y + dy;
                if (yy >= 0 && yy < h) bit_clear_row(bits.data(), stride, yy);
            }
        }
    }
    for (int y = 0; y < h; ++y)
        for (int x = std::max(0, w - 26); x < w; ++x)
            bit_set(bits.data(), stride, x, y, 0);
    for (int y = 0; y < std::min(3, h); ++y) bit_clear_row(bits.data(), stride, y);
    for (int y = std::max(0, h - 3); y < h; ++y) bit_clear_row(bits.data(), stride, y);
}

std::vector<Row> find_rows(const uint8_t* bits, int stride, int w, int h) {
    std::vector<int> ink((size_t)h, 0);
    for (int y = 0; y < h; ++y) {
        int s = 0;
        for (int x = 0; x < w; ++x) s += bit_at(bits, stride, x, y);
        ink[(size_t)y] = s;
    }
    std::vector<float> sm((size_t)h, 0.f);
    for (int y = 0; y < h; ++y) {
        float s = 0.f;
        for (int d = -2; d <= 2; ++d) {
            const int yy = y + d;
            if (yy >= 0 && yy < h) s += static_cast<float>(ink[(size_t)yy]);
        }
        sm[(size_t)y] = s / 5.f;
    }
    std::vector<Row> cores;
    int y = 0;
    while (y < h) {
        if (!(sm[(size_t)y] > 15.f)) { ++y; continue; }
        const int y0 = y;
        int last = y;
        ++y;
        while (y < h && (sm[(size_t)y] > 15.f || y - last <= 4)) {
            if (sm[(size_t)y] > 15.f) last = y;
            ++y;
        }
        const int y1 = last + 1;
        if (y1 - y0 >= 6) {
            int sum = 0;
            for (int yy = y0; yy < y1; ++yy) sum += ink[(size_t)yy];
            if (sum >= 300) cores.push_back({y0, y1});
        } else {
            ++y;
        }
    }
    std::vector<Row> rows;
    for (size_t i = 0; i < cores.size(); ++i) {
        int up = cores[i].y0, dn = cores[i].y1;
        const int lim_up = i ? cores[i - 1].y1 : 0;
        const int lim_dn = i + 1 < cores.size() ? cores[i + 1].y0 : h;
        while (up > lim_up && cores[i].y0 - up < 22 && ink[(size_t)(up - 1)] > 5) --up;
        while (dn < lim_dn && dn - cores[i].y1 < 22 && ink[(size_t)dn] > 5) ++dn;
        rows.push_back({up, dn});
    }
    return rows;
}

std::vector<Band> make_bands(const std::vector<Row>& rows, double gap_thr, int& next_group) {
    std::vector<Row> segs;
    for (const auto& r : rows) {
        if (!segs.empty() && r.y0 <= segs.back().y1 + 4)
            segs.back().y1 = std::max(segs.back().y1, r.y1);
        else
            segs.push_back(r);
    }
    std::vector<Band> out;
    for (const auto& s : segs) {
        if (out.empty() || s.y0 - out.back().y1 > gap_thr)
            out.push_back({s.y0, s.y1, next_group++});
        else
            out.back().y1 = std::max(out.back().y1, s.y1);
    }
    return out;
}

// 双线性缩放（半像素中心对齐，近似 Pillow BILINEAR）
void resize_bilinear(const uint8_t* src, int sh, int sw,
                     uint8_t* dst, int dh, int dw) {
    for (int dy = 0; dy < dh; ++dy) {
        const double sy = std::max(0.0, std::min(sh - 1.0, (dy + 0.5) * sh / dh - 0.5));
        const int y0 = static_cast<int>(sy), y1 = std::min(y0 + 1, sh - 1);
        const double fy = sy - y0;
        for (int dx = 0; dx < dw; ++dx) {
            const double sx = std::max(0.0, std::min(sw - 1.0, (dx + 0.5) * sw / dw - 0.5));
            const int x0 = static_cast<int>(sx), x1 = std::min(x0 + 1, sw - 1);
            const double fx = sx - x0;
            const double v = (1 - fy) * ((1 - fx) * src[(size_t)y0 * sw + x0] + fx * src[(size_t)y0 * sw + x1])
                           + fy * ((1 - fx) * src[(size_t)y1 * sw + x0] + fx * src[(size_t)y1 * sw + x1]);
            dst[(size_t)dy * dw + dx] = static_cast<uint8_t>(std::lround(v));
        }
    }
}

bool make_chw(const uint8_t* gray, const uint8_t* bits, int w, int bstride,
              const Row& row, int x0, int x1, float* chw, int& out_w) {
    const int y0 = row.y0, y1 = row.y1;
    int gx0 = x1, gy0 = y1, gx1 = x0 - 1, gy1 = y0 - 1;
    for (int y = y0; y < y1; ++y) {
        for (int x = x0; x < x1; ++x) {
            if (gray[(size_t)y * w + x] < 190) {
                if (x < gx0) gx0 = x;
                if (x > gx1) gx1 = x;
                if (y < gy0) gy0 = y;
                if (y > gy1) gy1 = y;
            }
        }
    }
    if (gx1 < gx0) {
        for (int y = y0; y < y1; ++y)
            for (int x = x0; x < x1; ++x)
                if (bit_at(bits, bstride, x, y)) {
                    if (x < gx0) gx0 = x;
                    if (x > gx1) gx1 = x;
                    if (y < gy0) gy0 = y;
                    if (y > gy1) gy1 = y;
                }
    }
    if (gx1 < gx0) return false;
    const int sh = gy1 - gy0 + 1, sw = gx1 - gx0 + 1;
    const int dh = RecEngine::H;
    // PP-OCRv4 rec 必须在固定 320 宽右侧补白，动态宽度会破坏位置编码
    const int dw = RecEngine::W;
    out_w = dw;
    static std::vector<uint8_t> tmp, rs;
    if (tmp.size() < (size_t)sh * sw) tmp.resize((size_t)sh * sw);
    for (int y = 0; y < sh; ++y)
        std::memcpy(&tmp[(size_t)y * sw], &gray[(size_t)(gy0 + y) * w + gx0], (size_t)sw);
    if (rs.size() < (size_t)dh * dw) rs.resize((size_t)dh * dw);
    resize_bilinear(tmp.data(), sh, sw, rs.data(), dh, dw);
    std::memset(chw, 0, (size_t)RecEngine::CHANNELS * dh * RecEngine::W * sizeof(float));
    for (int c = 0; c < RecEngine::CHANNELS; ++c) {
        float* plane = chw + (size_t)c * dh * RecEngine::W;
        for (int y = 0; y < dh; ++y)
            for (int x = 0; x < dw; ++x)
                plane[(size_t)y * RecEngine::W + x] = rs[(size_t)y * dw + x] / 127.5f - 1.0f;
    }
    return true;
}

}  // namespace

long current_rss_mb() {
    FILE* f = std::fopen("/proc/self/statm", "r");
    if (f) {
        long a = 0, b = 0;
        if (std::fscanf(f, "%ld %ld", &a, &b) == 2) { std::fclose(f); return b * 4 / 1024; }
        std::fclose(f);
    }
#if defined(__APPLE__)
    struct rusage u {};
    if (getrusage(RUSAGE_SELF, &u) == 0) return u.ru_maxrss / 1024 / 1024;
#endif
    return 0;
}

bool recognize_pages(const std::vector<std::string>& images,
                     const std::vector<std::string>& names,
                     RecEngine& engine, const Options& opt, Result& out) {
    const auto t0 = std::chrono::steady_clock::now();
    out = Result{};
    if (!engine.ready()) return false;

    std::vector<std::vector<int>> name_ids(names.size());
    for (size_t i = 0; i < names.size(); ++i)
        if (!engine.encode_name(names[i], name_ids[i])) return false;

    std::vector<float> chw((size_t)RecEngine::CHANNELS * RecEngine::H * RecEngine::W);
    std::vector<double> scores(names.size());
    int T = 0, C = 0;
    int next_group = 1;
    std::vector<std::vector<Band>> page_bands(images.size());

    std::vector<double> best_score(names.size(), -1e30);
    std::vector<Hit> best_hit(names.size());
    const bool dbg = std::getenv("OCR_MNN_DEBUG") != nullptr;

    for (size_t pi = 0; pi < images.size(); ++pi) {
        int w = 0, h = 0;
        std::vector<uint8_t> gray;
        if (dbg) std::fprintf(stderr, "decode start page %zu\n", pi);
        if (!decode_gray_fast(images[pi], opt.width, w, h, gray)) return false;
        int bstride = 0;
        std::vector<uint8_t> bits;
        preprocess(gray.data(), w, h, bits, bstride);
        const auto rows = find_rows(bits.data(), bstride, w, h);
        page_bands[pi] = make_bands(rows, opt.band_gap, next_group);
        if (dbg)
            std::fprintf(stderr, "page %zu decoded w=%d h=%d rss=%ldMB\n",
                         pi, w, h, current_rss_mb());

        // 固定大小开放寻址去重表（避免 std::set 节点分配与碎片）
        static uint32_t seen_keys[4096];
        std::memset(seen_keys, 0, sizeof(seen_keys));
        const int wcap = std::min(w - 1, 790);
        for (const auto& row : rows) {
            long row_ink = 0;
            for (int y = row.y0; y < row.y1; ++y)
                for (int x = 0; x < w; ++x) row_ink += bit_at(bits.data(), bstride, x, y);
            if (row_ink < 450) continue;
            const int wlens[3] = {80, 108, 140};
            for (int wi = 0; wi < 3; ++wi) {
                const int wlen = wlens[wi];
                if (wlen >= wcap) continue;
                for (int x0 = 25; x0 <= wcap - wlen; x0 += 22) {
                    const int x1 = x0 + wlen;
                    long ink = 0;
                    for (int y = row.y0; y < row.y1; ++y)
                        for (int x = x0; x < x1; ++x) ink += bit_at(bits.data(), bstride, x, y);
                    if (ink < 120) continue;
                    const uint32_t key = (uint32_t)((row.y0 * 1024 + row.y1) * 1024 + x0 * 1024 + x1) | 1u;
                    uint32_t h = (key * 2654435761u) & 4095u;
                    bool dup = false;
                    for (int probe = 0; probe < 64; ++probe) {
                        uint32_t& slot = seen_keys[(h + probe) & 4095u];
                        if (slot == 0) { slot = key; break; }
                        if (slot == key) { dup = true; break; }
                    }
                    if (dup) continue;
                    ++out.total_windows;
                    int win_w = RecEngine::W;
                    if (!make_chw(gray.data(), bits.data(), w, bstride, row, x0, x1, chw.data(), win_w)) continue;
                    if (dbg && out.total_windows <= 2)
                        std::fprintf(stderr, "before engine.run #%d W=%d\n", out.total_windows, win_w);
                    if (!engine.run(chw.data(), win_w)) return false;
                    if (dbg && out.total_windows <= 2)
                        std::fprintf(stderr, "after engine.run #%d\n", out.total_windows);
                    const float* probs = engine.last_probs(T, C);
                    if (!probs) return false;
                    double sorted[2] = {-1e30, -1e30};
                    for (size_t ni = 0; ni < names.size(); ++ni) {
                        const double sc = engine.ctc_score(probs, T, C, name_ids[ni]);
                        scores[ni] = sc;
                        if (sc > sorted[0]) { sorted[1] = sorted[0]; sorted[0] = sc; }
                        else if (sc > sorted[1]) sorted[1] = sc;
                    }
                    const double margin = sorted[0] - sorted[1];
                    if (dbg && out.total_windows % 300 == 0)
                        std::fprintf(stderr, "windows=%d rss=%ldMB\n",
                                     out.total_windows, current_rss_mb());
                    if (sorted[0] < opt.min_score || margin < opt.min_margin) continue;
                    for (size_t ni = 0; ni < names.size(); ++ni) {
                        const double sc = scores[ni];
                        if (sc < opt.min_score || sc < best_score[ni]) continue;
                        best_score[ni] = sc;
                        best_hit[ni] = {(int)ni, sc, margin, 0, (int)pi,
                                        x0, row.y0, x1, row.y1};
                    }
                }
            }
        }
    }

    const int ngroups = next_group - 1;
    out.groups.assign((size_t)ngroups, {});
    for (size_t ni = 0; ni < names.size(); ++ni) {
        if (best_score[ni] <= -1e29) continue;
        Hit hit = best_hit[ni];
        const double yc = (hit.y0 + hit.y1) / 2.0;
        int g = 0;
        for (const auto& b : page_bands[(size_t)hit.page]) {
            if (yc >= b.y0 - opt.band_pad && yc <= b.y1 + opt.band_pad) { g = b.group; break; }
        }
        if (g <= 0) { out.rejected.push_back((int)ni); continue; }
        hit.group = g;
        out.hits.push_back(hit);
        out.groups[(size_t)(g - 1)].push_back((int)ni);
    }
    out.elapsed_ms = std::chrono::duration<double, std::milli>(
        std::chrono::steady_clock::now() - t0).count();
    out.rss_mb = current_rss_mb();
    return true;
}

}  // namespace ocr_mnn
