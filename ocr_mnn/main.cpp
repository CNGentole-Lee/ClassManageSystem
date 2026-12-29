// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
// 轻量 MNN 识别 CLI：PP-OCRv4 rec(int8) + 自研切行/滑窗 + 名单 CTC + 版面分组。
#include "pipeline.hpp"
#include "names_file.hpp"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

namespace {

std::string json_escape(const std::string& s) {
    std::string out;
    for (char c : s) {
        if (c == '"' || c == '\\') { out.push_back('\\'); out.push_back(c); }
        else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else out.push_back(c);
    }
    return out;
}

}  // namespace

int main(int argc, char** argv) {
    std::vector<std::string> images;
    std::string names_ini, names_file, list_id, model, dict, out_path;
    ocr_mnn::Options opt;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        auto next = [&]() -> std::string { return i + 1 < argc ? argv[++i] : ""; };
        if (a == "--image") images.push_back(next());
        else if (a == "--names-ini") names_ini = next();
        else if (a == "--names-file") names_file = next();
        else if (a == "--list-id") list_id = next();
        else if (a == "--model") model = next();
        else if (a == "--dict") dict = next();
        else if (a == "--out") out_path = next();
        else if (a == "--gap") opt.band_gap = std::atof(next().c_str());
        else if (a == "--score") opt.min_score = std::atof(next().c_str());
        else if (a == "--margin") opt.min_margin = std::atof(next().c_str());
        else if (a == "--width") opt.width = std::atoi(next().c_str());
    }
    if (images.empty() || names_ini.empty() + names_file.empty() != 1 || model.empty() || dict.empty()) {
        std::cerr << "usage: ocr_mnn_cli --image IMG [--image IMG2...] "
                     "(--names-ini INI [--list-id ID] | --names-file TXT) "
                     "--model rec_w8.mnn --dict ppocr_keys_v1.txt "
                     "[--out result.json] [--gap 60] [--score -7] [--margin 2]\n";
        return 2;
    }
    std::vector<std::string> names;
    if (!names_file.empty()) {
        if (!ocr_mnn::read_names_txt(names_file, names)) {
            std::cerr << "cannot read names file\n"; return 1;
        }
    } else {
        if (!ocr_mnn::read_names_ini(names_ini, list_id, names)) {
            std::cerr << "cannot read names.ini\n"; return 1;
        }
    }
    ocr_mnn::RecEngine engine;
    if (std::getenv("OCR_MNN_DEBUG"))
        std::fprintf(stderr, "before engine.init\n");
    if (!engine.init(model, dict)) {
        std::cerr << "cannot init MNN engine (model=" << model << ", dict=" << dict << ")\n";
        return 1;
    }
    if (std::getenv("OCR_MNN_DEBUG"))
        std::fprintf(stderr, "after engine.init rss=%ldMB\n", ocr_mnn::current_rss_mb());
    ocr_mnn::Result res;
    if (!ocr_mnn::recognize_pages(images, names, engine, opt, res)) {
        std::cerr << "recognition failed\n"; return 1;
    }
    std::string json = "{\"windows\":" + std::to_string(res.total_windows)
                     + ",\"rss_mb\":" + std::to_string(res.rss_mb)
                     + ",\"ms\":" + std::to_string((long)res.elapsed_ms)
                     + ",\"groups\":[";
    for (size_t g = 0; g < res.groups.size(); ++g) {
        if (g) json += ",";
        json += "[";
        for (size_t k = 0; k < res.groups[g].size(); ++k) {
            if (k) json += ",";
            json += "\"" + json_escape(names[(size_t)res.groups[g][k]]) + "\"";
        }
        json += "]";
    }
    json += "],\"hits\":[";
    for (size_t i = 0; i < res.hits.size(); ++i) {
        if (i) json += ",";
        const auto& h = res.hits[i];
        json += "{\"name\":\"" + json_escape(names[(size_t)h.name_idx]) + "\","
              + "\"group\":" + std::to_string(h.group) + ","
              + "\"score\":" + std::to_string(h.score) + ","
              + "\"margin\":" + std::to_string(h.margin) + ","
              + "\"page\":" + std::to_string(h.page) + ","
              + "\"box\":[" + std::to_string(h.x0) + "," + std::to_string(h.y0) + ","
              + std::to_string(h.x1) + "," + std::to_string(h.y1) + "]}";
    }
    json += "],\"rejected\":[";
    for (size_t i = 0; i < res.rejected.size(); ++i) {
        if (i) json += ",";
        json += "\"" + json_escape(names[(size_t)res.rejected[i]]) + "\"";
    }
    json += "]}\n";
    if (!out_path.empty()) {
        std::ofstream f(out_path);
        f << json;
    }
    std::cout << json;
    return 0;
}
