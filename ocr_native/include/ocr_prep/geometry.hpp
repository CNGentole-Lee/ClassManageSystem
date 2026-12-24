// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../../LICENSE
#pragma once

#include "image.hpp"

namespace ocr_prep {

/// 双线性旋转（角度单位为度，逆时针为正），输出保持原尺寸。
Image rotate(const Image& src, int width, int height, double angle_deg);

/// 估计文本倾角：水平投影方差最大化（电赛常用的轻量级 deskew）。
/// 返回需要施加的旋转角度（度），即对原图旋转 -estimate 即可扶正。
double estimate_skew(const Image& src, int width, int height, double max_angle = 6.0);

/// 按估计倾角扶正图像；本来就是水平时近似恒等变换。
Image deskew(const Image& src, int width, int height, double max_angle = 6.0);

}  // namespace ocr_prep
