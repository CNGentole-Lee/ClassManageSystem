// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#pragma once

#include <string>
#include <vector>

namespace ocr_mnn {

/// 读取纯文本名单（每行一个 UTF-8 姓名）。
bool read_names_txt(const std::string& path, std::vector<std::string>& names);

/// 读取 names.ini 中 active（或指定 id）的名单 JSON 数组。
bool read_names_ini(const std::string& path, const std::string& list_id,
                    std::vector<std::string>& names);

}  // namespace ocr_mnn
