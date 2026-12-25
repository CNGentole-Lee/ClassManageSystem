// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#include "names_file.hpp"

#include <fstream>
#include <sstream>

namespace ocr_mnn {
namespace {

std::string trim(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t' || s[a] == '\r' || s[a] == '\n')) ++a;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r' || s[b - 1] == '\n')) --b;
    return s.substr(a, b - a);
}

std::vector<std::string> parse_json_array(const std::string& line) {
    std::vector<std::string> out;
    const size_t lb = line.find('[');
    const size_t rb = line.rfind(']');
    if (lb == std::string::npos || rb == std::string::npos || rb <= lb) return out;
    std::string body = line.substr(lb + 1, rb - lb - 1);
    for (size_t i = 0; i < body.size();) {
        if (body[i] != '"') { ++i; continue; }
        ++i;
        std::string name;
        while (i < body.size() && body[i] != '"') {
            if (body[i] == '\\' && i + 1 < body.size()) ++i;
            name.push_back(body[i++]);
        }
        if (!name.empty()) out.push_back(name);
        while (i < body.size() && body[i] != '"') ++i;
        if (i < body.size()) ++i;
    }
    return out;
}

}  // namespace

bool read_names_txt(const std::string& path, std::vector<std::string>& names) {
    std::ifstream f(path);
    if (!f) return false;
    names.clear();
    std::string line;
    while (std::getline(f, line)) {
        line = trim(line);
        if (!line.empty()) names.push_back(line);
    }
    return true;
}

bool read_names_ini(const std::string& path, const std::string& list_id,
                    std::vector<std::string>& names) {
    std::ifstream f(path);
    if (!f) return false;
    std::string section, active, target = list_id;
    std::string line;
    while (std::getline(f, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#' || line[0] == ';') continue;
        if (line.front() == '[' && line.back() == ']') {
            section = trim(line.substr(1, line.size() - 2));
            continue;
        }
        const size_t eq = line.find('=');
        if (eq == std::string::npos) continue;
        const std::string key = trim(line.substr(0, eq));
        const std::string val = trim(line.substr(eq + 1));
        if (section == "index" && key == "active") active = val;
        if (section == "index" && key == "ids" && target.empty()) {
            std::istringstream ss(val);
            std::string id;
            if (ss >> id) target = id;
        }
    }
    if (target.empty()) target = active;
    if (target.empty()) return false;
    f.clear();
    f.seekg(0);
    section.clear();
    while (std::getline(f, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#' || line[0] == ';') continue;
        if (line.front() == '[' && line.back() == ']') {
            section = trim(line.substr(1, line.size() - 2));
            continue;
        }
        if (section == "list." + target) {
            const size_t eq = line.find('=');
            if (eq == std::string::npos) continue;
            if (trim(line.substr(0, eq)) == "names") {
                names = parse_json_array(line.substr(eq + 1));
                return !names.empty();
            }
        }
    }
    return false;
}

}  // namespace ocr_mnn
