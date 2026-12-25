// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#ifdef _WIN32
#include "mnn_win_api.hpp"
// 仅使用 Tensor 的 inline 读取（mBuffer.host / length），不调用其非 inline 成员。
#include <MNN/Tensor.hpp>
namespace ocr_mnn {
using MnnTensorT = MNN::Tensor;
}
#else
#include <MNN/Interpreter.hpp>
#include <MNN/Tensor.hpp>
namespace ocr_mnn {
using MnnTensorT = MNN::Tensor;
}
#endif

namespace ocr_mnn {

/// PP-OCRv4 mobile rec（MNN int8 权重量化）封装：仅识别，不加载检测模型。
class RecEngine {
public:
    static constexpr int H = 48;
    static constexpr int W = 320;
    static constexpr int CHANNELS = 3;
    /// MNN::Tensor::DimensionType::CAFFE
    static constexpr int kDimCaffe = 1;

    bool init(const std::string& model_path, const std::string& dict_path);
    bool ready() const { return net_ != nullptr && session_ != nullptr; }

    /// 输入 3x48xW FP32（归一化到 [-1,1]），结果留在引擎内部缓冲。
    bool run(const float* chw, int W);
    /// 直接返回上一次推理的输出缓冲（零拷贝），形状 T x C。
    const float* last_probs(int& T, int& C) const;

    /// 把 UTF-8 姓名映射到字典类号（1..6623）；任一字符不在字典内返回 false。
    bool encode_name(const std::string& utf8_name, std::vector<int>& ids) const;

    /// CTC forward 归一化对数概率：ctc_logp(probs, ids) / ids.size()
    double ctc_score(const float* probs, int T, int C,
                     const std::vector<int>& ids) const;

private:
#ifdef _WIN32
    // CLI 为一次性进程：引擎/会话/宿主张量在退出时统一回收，
    // 避免跨 CRT（mingw ↔ msvcrt）的堆释放不匹配。
    MnnNet* net_ = nullptr;
    MnnSession* session_ = nullptr;
    MnnTensor* in_ = nullptr;
    MnnTensor* out_ = nullptr;
    MnnTensorT* host_in_ = nullptr;
    MnnTensorT* host_out_ = nullptr;
    WinScheduleConfig sched_{};
    WinBackendConfig backend_{};
    WinVec shape_{};
    int shape_data_[4] = {1, CHANNELS, H, W};
#else
    std::shared_ptr<MNN::Interpreter> net_;
    MNN::Session* session_ = nullptr;
    std::unique_ptr<MNN::Tensor> host_in_;
    std::unique_ptr<MNN::Tensor> host_out_;
#endif
    int cur_w_ = W;
    std::vector<int> dict_;                 // unicode codepoint -> class id (1-based)
};

}  // namespace ocr_mnn
