// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
//
// ocr_prep —— 手写名单的图像前端（纯 C++17，无第三方依赖）
// 用法: ocr_prep <input.pgm> <output_prefix>
// stdout: {"passes":["<prefix>_pass0.pgm", ...], "width":W, "height":H}

#include "ocr_prep/image.hpp"
#include "ocr_prep/pipeline.hpp"

#include <iostream>
#include <string>

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: ocr_prep <input.pgm> <output_prefix>\n";
        return 2;
    }
    int w = 0, h = 0;
    ocr_prep::Image raw;
    if (!ocr_prep::read_pgm(argv[1], w, h, raw)) {
        std::cerr << "failed to read PGM: " << argv[1] << "\n";
        return 1;
    }
    const std::string prefix = argv[2];
    const auto passes = ocr_prep::build_passes(raw, w, h);
    for (const auto& p : passes) {
        if (!ocr_prep::write_pgm(prefix + "_" + p.name + ".pgm", p.width, p.height, p.data)) {
            std::cerr << "failed to write PGM\n";
            return 1;
        }
    }
    std::cout << "{\"passes\":[";
    for (size_t i = 0; i < passes.size(); ++i) {
        if (i) std::cout << ",";
        std::cout << "\"" << prefix << "_" << passes[i].name << ".pgm\"";
    }
    std::cout << "],\"width\":" << (w * 2) << ",\"height\":" << (h * 2) << "}\n";
    return 0;
}
