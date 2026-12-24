// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#include "ocr_prep/image.hpp"

#include <cctype>
#include <fstream>

namespace ocr_prep {
namespace {

bool skip_comments_and_spaces(std::istream& in) {
    while (in.peek() == '#' || std::isspace(static_cast<unsigned char>(in.peek()))) {
        if (in.peek() == '#') {
            std::string line;
            std::getline(in, line);
        } else {
            in.get();
        }
    }
    return static_cast<bool>(in);
}

}  // namespace

bool read_pgm(const std::string& path, int& width, int& height, Image& data) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::string magic;
    in >> magic;
    if (magic != "P5" || !skip_comments_and_spaces(in)) return false;
    in >> width >> height;
    int maxval = 255;
    if (!skip_comments_and_spaces(in)) return false;
    in >> maxval;
    if (width <= 0 || height <= 0 || maxval != 255) return false;
    in.get();  // 恰好一个空白字符
    data.resize(static_cast<size_t>(width) * height);
    return static_cast<bool>(in.read(reinterpret_cast<char*>(data.data()),
                                     static_cast<std::streamsize>(data.size())));
}

bool write_pgm(const std::string& path, int width, int height, const Image& data) {
    std::ofstream out(path, std::ios::binary);
    if (!out) return false;
    out << "P5\n" << width << " " << height << "\n255\n";
    return static_cast<bool>(out.write(reinterpret_cast<const char*>(data.data()),
                                       static_cast<std::streamsize>(data.size())));
}

}  // namespace ocr_prep
