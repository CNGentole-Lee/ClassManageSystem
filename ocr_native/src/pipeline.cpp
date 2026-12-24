// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/pipeline.hpp"
#include "ocr_prep/filters.hpp"
#include "ocr_prep/geometry.hpp"

namespace ocr_prep {

std::vector<Pass> build_passes(const Image& raw, int w, int h) {
    const Image clean = remove_rules(raw, w, h);
    const Image straight = deskew(clean, w, h);
    // split_wide_blobs 作为可选几何算子保留并单测；默认管线不启用：
    // 实测在未粘连的手写行上误切笔画，导致组头漏检，收益为负。
    return {
        {"pass0", upscale2x(local_contrast(clean, w, h), w, h), w * 2, h * 2},
        {"pass1", upscale2x(adaptive_binarize(clean, w, h), w, h), w * 2, h * 2},
        {"pass2", upscale2x(local_contrast(raw, w, h), w, h), w * 2, h * 2},
        {"pass3", upscale2x(local_contrast(straight, w, h), w, h), w * 2, h * 2},
    };
}

}  // namespace ocr_prep
