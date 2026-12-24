// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
// 纯标准库单元测试：不依赖 gtest，可直接编译运行。

#include "ocr_prep/filters.hpp"
#include "ocr_prep/image.hpp"
#include "ocr_prep/integral.hpp"
#include "ocr_prep/pipeline.hpp"

#include <chrono>
#include <cstdio>
#include <filesystem>
#include <iostream>
#include <string>

namespace {

int failures = 0;

void check(bool ok, const char* label) {
    std::cout << (ok ? "[OK  ] " : "[FAIL] ") << label << "\n";
    if (!ok) ++failures;
}

std::string temp_path(const char* name) {
    const auto tick = std::chrono::steady_clock::now().time_since_epoch().count();
    return (std::filesystem::temp_directory_path() /
            (std::string(name) + "_" + std::to_string(tick) + ".pgm")).string();
}

}  // namespace

int main() {
    using namespace ocr_prep;

    // 1. PGM 往返
    Image img = {0, 64, 128, 255, 10, 20, 30, 40, 200, 190, 180, 170};
    const std::string tmp = temp_path("ocr_prep_test");
    check(write_pgm(tmp, 4, 3, img), "write_pgm succeeds");
    int w = 0, h = 0;
    Image back;
    check(read_pgm(tmp, w, h, back), "read_pgm succeeds");
    check(w == 4 && h == 3 && back == img, "PGM round-trip preserves pixels");
    std::remove(tmp.c_str());

    // 2. 积分图
    Integral integral(img, 4, 3);
    check(integral.rect(0, 0, 4, 3) == 0 + 64 + 128 + 255 + 10 + 20 + 30 + 40 + 200 + 190 + 180 + 170,
          "integral full rect");
    check(integral.rect(1, 1, 3, 3) == 20 + 30 + 190 + 180, "integral sub rect");
    check(integral.rect(-5, -5, 99, 99) == integral.rect(0, 0, 4, 3), "integral clamps bounds");

    // 3. 去横线：长横线擦除，短竖笔画保留
    Image rules(40 * 10, 255);
    for (int x = 0; x < 40; ++x) rules[5 * 40 + x] = 0;      // 满宽横线
    for (int y = 0; y < 10; ++y) rules[y * 40 + 2] = 0;      // 短竖笔画
    Image cleaned = remove_rules(rules, 40, 10);
    check(cleaned[5 * 40 + 20] == 255, "long horizontal rule erased");
    check(cleaned[3 * 40 + 2] == 0, "short vertical stroke preserved");

    // 4. 局部对比度与自适应二值化
    Image contrast = local_contrast(img, 4, 3);
    check(contrast.size() == img.size(), "local_contrast keeps size");
    Image bin = adaptive_binarize(img, 4, 3);
    bool binary_only = true;
    for (uint8_t v : bin) if (v != 0 && v != 255) binary_only = false;
    check(binary_only, "adaptive_binarize outputs 0/255 only");

    // 5. 2x 放大
    Image up = upscale2x(img, 4, 3);
    check(up.size() == static_cast<size_t>(8 * 6), "upscale2x doubles dimensions");
    check(up[0] == 0 && up[6 * 8 - 1] == 170, "upscale2x preserves corners");

    // 6. 管线输出三份 pass
    auto passes = build_passes(img, 4, 3);
    check(passes.size() == 3, "build_passes produces three passes");
    check(passes[0].name == "pass0" && passes[1].name == "pass1" && passes[2].name == "pass2",
          "pass names stable");
    bool sizes_ok = true;
    for (const auto& p : passes) {
        if (p.width != 8 || p.height != 6 || p.data.size() != 48) sizes_ok = false;
    }
    check(sizes_ok, "all passes are 2x enlarged");

    std::cout << (failures ? "FAILED " + std::to_string(failures) : "ALL PASSED") << "\n";
    return failures ? 1 : 0;
}
