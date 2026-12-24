// Copyright 2026 ClassManageSystem contributors
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//
// ocr_prep —— 手写名单的图像前端（电赛/嵌入式常用轻量视觉算法，纯 C++17，无第三方依赖）
//
// Python 侧把图片解码为单通道 PGM(P5) 传入，本程序生成多份增强图供 OCR 多 pass
// 识别与投票融合：
//   pass0: 去横线 + 局部对比度增强 + 2x 放大（保真增强）
//   pass1: 去横线 + 局部自适应二值化 + 2x 放大（突出浅淡字迹）
//   pass2: 仅局部对比度增强 + 2x 放大（横线保留，防止去线误伤笔画）
//
// 用法: ocr_prep <input.pgm> <output_prefix>
// stdout: {"passes":["<prefix>_pass0.pgm", ...], "width":W, "height":H}

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

namespace {

using Image = std::vector<uint8_t>;

bool read_pgm(const std::string& path, int& w, int& h, Image& data) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::string magic;
    in >> magic;
    if (magic != "P5") return false;
    auto skip_comments = [&]() {
        while (in.peek() == '#' || std::isspace(static_cast<unsigned char>(in.peek()))) {
            if (in.peek() == '#') {
                std::string line;
                std::getline(in, line);
            } else {
                in.get();
            }
        }
    };
    skip_comments();
    in >> w >> h;
    int maxval = 255;
    skip_comments();
    in >> maxval;
    if (w <= 0 || h <= 0 || maxval != 255) return false;
    in.get();  // 恰好一个空白字符
    data.resize(static_cast<size_t>(w) * h);
    return static_cast<bool>(in.read(reinterpret_cast<char*>(data.data()),
                                     static_cast<std::streamsize>(data.size())));
}

bool write_pgm(const std::string& path, int w, int h, const Image& data) {
    std::ofstream out(path, std::ios::binary);
    if (!out) return false;
    out << "P5\n" << w << " " << h << "\n255\n";
    return static_cast<bool>(out.write(reinterpret_cast<const char*>(data.data()),
                                       static_cast<std::streamsize>(data.size())));
}

class Integral {
public:
    Integral(const Image& img, int w, int h) : w_(w), h_(h), sum_(static_cast<size_t>(w + 1) * (h + 1), 0) {
        for (int y = 0; y < h; ++y) {
            uint64_t row = 0;
            for (int x = 0; x < w; ++x) {
                row += img[static_cast<size_t>(y) * w + x];
                sum_[static_cast<size_t>(y + 1) * (w + 1) + (x + 1)] =
                    sum_[static_cast<size_t>(y) * (w + 1) + (x + 1)] + row;
            }
        }
    }
    uint64_t rect(int x0, int y0, int x1, int y1) const {
        x0 = std::max(0, std::min(x0, w_));
        y0 = std::max(0, std::min(y0, h_));
        x1 = std::max(0, std::min(x1, w_));
        y1 = std::max(0, std::min(y1, h_));
        return sum_[static_cast<size_t>(y1) * (w_ + 1) + x1]
             - sum_[static_cast<size_t>(y0) * (w_ + 1) + x1]
             - sum_[static_cast<size_t>(y1) * (w_ + 1) + x0]
             + sum_[static_cast<size_t>(y0) * (w_ + 1) + x0];
    }
private:
    int w_, h_;
    std::vector<uint64_t> sum_;
};

inline uint8_t clamp8(double v) {
    return static_cast<uint8_t>(std::max(0.0, std::min(255.0, v)));
}

// 擦除长横线：只擦「连续黑段足够长」的部分，保留横穿横线的竖直笔画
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

// 局部对比度增强（积分图加速的邻域归一化，等价于轻量 CLAHE）
Image local_contrast(const Image& src, int w, int h, int radius = 18, double gain = 1.5) {
    Integral integral(src, w, h);
    Image out(src.size());
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            uint64_t n = static_cast<uint64_t>((2 * radius + 1) * (2 * radius + 1));
            double mean = static_cast<double>(integral.rect(x - radius, y - radius,
                                                            x + radius + 1, y + radius + 1)) / n;
            double v = src[static_cast<size_t>(y) * w + x];
            out[static_cast<size_t>(y) * w + x] = clamp8(128.0 + (v - mean) * gain + (v - 128.0) * 0.35);
        }
    }
    return out;
}

// 局部自适应二值化（Sauvola 简化版，对光照不均与纸背透字更稳）
Image adaptive_binarize(const Image& src, int w, int h, int radius = 24) {
    Integral integral(src, w, h);
    Image out(src.size());
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            uint64_t n = static_cast<uint64_t>((2 * radius + 1) * (2 * radius + 1));
            double mean = static_cast<double>(integral.rect(x - radius, y - radius,
                                                            x + radius + 1, y + radius + 1)) / n;
            double v = src[static_cast<size_t>(y) * w + x];
            out[static_cast<size_t>(y) * w + x] = (v < mean - 10.0) ? 0 : 255;
        }
    }
    return out;
}

// 双线性 2x 放大：手写小字放大后识别更稳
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

}  // namespace

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: ocr_prep <input.pgm> <output_prefix>\n";
        return 2;
    }
    int w = 0, h = 0;
    Image raw;
    if (!read_pgm(argv[1], w, h, raw)) {
        std::cerr << "failed to read PGM: " << argv[1] << "\n";
        return 1;
    }
    const std::string prefix = argv[2];
    Image clean = remove_rules(raw, w, h);

    const Image p0 = upscale2x(local_contrast(clean, w, h), w, h);
    const Image p1 = upscale2x(adaptive_binarize(clean, w, h), w, h);
    const Image p2 = upscale2x(local_contrast(raw, w, h), w, h);
    const std::string n0 = prefix + "_pass0.pgm";
    const std::string n1 = prefix + "_pass1.pgm";
    const std::string n2 = prefix + "_pass2.pgm";
    if (!write_pgm(n0, w * 2, h * 2, p0) ||
        !write_pgm(n1, w * 2, h * 2, p1) ||
        !write_pgm(n2, w * 2, h * 2, p2)) {
        std::cerr << "failed to write PGM\n";
        return 1;
    }
    std::cout << "{\"passes\":[\"" << n0 << "\",\"" << n1 << "\",\"" << n2
              << "\"],\"width\":" << (w * 2) << ",\"height\":" << (h * 2) << "}\n";
    return 0;
}
