// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#include "image_decode_fast.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

#ifndef _WIN32
extern "C" {
#include <jpeglib.h>
}
#endif

namespace ocr_mnn {
namespace {

#ifndef _WIN32
bool decode_jpeg_scaled(const std::string& path, int target_width,
                        int& width, int& height, std::vector<uint8_t>& gray) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) return false;
    jpeg_decompress_struct cinfo{};
    jpeg_error_mgr jerr{};
    cinfo.err = jpeg_std_error(&jerr);
    jpeg_create_decompress(&cinfo);
    jpeg_stdio_src(&cinfo, f);
    if (jpeg_read_header(&cinfo, TRUE) != JPEG_HEADER_OK) {
        jpeg_destroy_decompress(&cinfo);
        std::fclose(f);
        return false;
    }
    const int ow = static_cast<int>(cinfo.image_width);
    const int oh = static_cast<int>(cinfo.image_height);
    const int th = std::max(1, static_cast<int>(std::lround((double)oh * target_width / ow)));
    int denom = 1;
    if (ow >= target_width * 2) denom = 2;
    cinfo.scale_num = 1;
    cinfo.scale_denom = denom;
    cinfo.out_color_space = JCS_GRAYSCALE;
    if (!jpeg_start_decompress(&cinfo)) {
        jpeg_destroy_decompress(&cinfo);
        std::fclose(f);
        return false;
    }
    const int dw = static_cast<int>(cinfo.output_width);
    const int dh = static_cast<int>(cinfo.output_height);
    std::vector<uint8_t> raw((size_t)dw * (size_t)dh);
    while (cinfo.output_scanline < cinfo.output_height) {
        JSAMPROW row = &raw[(size_t)cinfo.output_scanline * (size_t)dw];
        if (jpeg_read_scanlines(&cinfo, &row, 1) != 1) break;
    }
    jpeg_finish_decompress(&cinfo);
    jpeg_destroy_decompress(&cinfo);
    std::fclose(f);

    if (dw == target_width && dh == th) {
        gray.swap(raw);
        width = dw;
        height = dh;
        return true;
    }
    // 少数非 2 倍尺寸：双线性缩放到精确目标宽高
    gray.resize((size_t)target_width * (size_t)th);
    for (int y = 0; y < th; ++y) {
        const double sy = std::max(0.0, std::min(dh - 1.0, (y + 0.5) * dh / th - 0.5));
        const int y0 = static_cast<int>(sy), y1 = std::min(y0 + 1, dh - 1);
        const double fy = sy - y0;
        for (int x = 0; x < target_width; ++x) {
            const double sx = std::max(0.0, std::min(dw - 1.0, (x + 0.5) * dw / target_width - 0.5));
            const int x0 = static_cast<int>(sx), x1 = std::min(x0 + 1, dw - 1);
            const double fx = sx - x0;
            const double v = (1 - fy) * ((1 - fx) * raw[(size_t)y0 * dw + x0] + fx * raw[(size_t)y0 * dw + x1])
                           + fy * ((1 - fx) * raw[(size_t)y1 * dw + x0] + fx * raw[(size_t)y1 * dw + x1]);
            gray[(size_t)y * target_width + x] = static_cast<uint8_t>(std::lround(v));
        }
    }
    width = target_width;
    height = th;
    return true;
}

#endif
}  // namespace

bool decode_gray_fast(const std::string& path, int target_width,
                      int& width, int& height, std::vector<uint8_t>& gray) {
#ifdef _WIN32
    // Windows 用系统自带 WIC 解码并按 target_width 缩放：零第三方 DLL，
    // 避免 libjpeg-turbo 的 jpeg_decompress_struct / jmp_buf 跨 DLL ABI 风险。
    // JPEG 仍走同一路径；WIC 支持 JPEG/PNG/BMP 等格式。
    return decode_gray_fallback(path, target_width, width, height, gray);
#else
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) return false;
    const unsigned char magic[3] = {0, 0, 0};
    const size_t n = std::fread((void*)magic, 1, 3, f);
    std::fclose(f);
    if (n == 3 && magic[0] == 0xFF && magic[1] == 0xD8 && magic[2] == 0xFF)
        return decode_jpeg_scaled(path, target_width, width, height, gray);
    return decode_gray_fallback(path, target_width, width, height, gray);
#endif
}

}  // namespace ocr_mnn
