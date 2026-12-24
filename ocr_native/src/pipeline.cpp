// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/pipeline.hpp"
#include "ocr_prep/filters.hpp"

namespace ocr_prep {

std::vector<Pass> build_passes(const Image& raw, int w, int h) {
    const Image clean = remove_rules(raw, w, h);
    return {
        {"pass0", upscale2x(local_contrast(clean, w, h), w, h), w * 2, h * 2},
        {"pass1", upscale2x(adaptive_binarize(clean, w, h), w, h), w * 2, h * 2},
        {"pass2", upscale2x(local_contrast(raw, w, h), w, h), w * 2, h * 2},
    };
}

}  // namespace ocr_prep
