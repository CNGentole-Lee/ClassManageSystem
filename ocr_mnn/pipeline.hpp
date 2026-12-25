// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#pragma once

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#include "mnn_rec.hpp"

namespace ocr_mnn {

struct Hit {
    int name_idx = -1;
    double score = 0.0;
    double margin = 0.0;
    int group = 0;
    int page = 0;
    int x0 = 0, y0 = 0, x1 = 0, y1 = 0;
};

struct Result {
    std::vector<Hit> hits;                  // 每人最佳窗口（已过置信/间隔门槛）
    std::vector<std::vector<int>> groups;   // 组号(1..N) -> 名单下标，按 y 从上到下
    std::vector<int> rejected;              // 过门槛但落在组带外（背透/噪声）的姓名下标
    int total_windows = 0;
    long rss_mb = 0;
    double elapsed_ms = 0;
};

struct Options {
    int width = 800;
    double band_gap = 60.0;      // 行段间距大于此值视为组分隔（800 宽坐标系）
    double band_pad = 25.0;      // 组带上下容差
    double min_score = -7.0;     // 名单 CTC 归一化对数概率下限
    double min_margin = 2.0;     // top1-top2 间隔下限
};

/// 多页识别 + 版面分组：解码 → 去线二值 → 行/组带 → 滑窗 → MNN rec → 名单 CTC。
long current_rss_mb();

bool recognize_pages(const std::vector<std::string>& images,
                     const std::vector<std::string>& names,
                     RecEngine& engine, const Options& opt, Result& out);

}  // namespace ocr_mnn
