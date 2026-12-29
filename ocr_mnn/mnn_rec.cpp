// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
#include "mnn_rec.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <limits>
#include <memory>

namespace ocr_mnn {
namespace {

std::vector<uint16_t> utf8_codepoints(const std::string& s) {
    std::vector<uint16_t> out;
    for (size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        uint32_t cp = 0;
        int n = 1;
        if ((c & 0x80) == 0) { cp = c; n = 1; }
        else if ((c & 0xE0) == 0xC0) { cp = c & 0x1F; n = 2; }
        else if ((c & 0xF0) == 0xE0) { cp = c & 0x0F; n = 3; }
        else if ((c & 0xF8) == 0xF0) { cp = c & 0x07; n = 4; }
        else { ++i; continue; }
        if (i + n > s.size()) break;
        for (int k = 1; k < n; ++k)
            cp = (cp << 6) | (static_cast<unsigned char>(s[i + k]) & 0x3F);
        i += n;
        if (cp <= 0xFFFF) out.push_back(static_cast<uint16_t>(cp));
    }
    return out;
}

}  // namespace

bool RecEngine::init(const std::string& model_path, const std::string& dict_path) {
    const bool dbg = std::getenv("OCR_MNN_DEBUG") != nullptr;
    if (dbg) std::fprintf(stderr, "init: createFromFile\n");
    net_.reset(MNN::Interpreter::createFromFile(model_path.c_str()));
    if (!net_) return false;
    if (dbg) std::fprintf(stderr, "init: createSession\n");
    MNN::ScheduleConfig cfg;
    cfg.type = MNN_FORWARD_CPU;
    cfg.numThread = 1;
    MNN::BackendConfig bc;
    bc.memory = MNN::BackendConfig::Memory_Low;
    bc.power = MNN::BackendConfig::Power_Low;
    bc.precision = MNN::BackendConfig::Precision_Low;
    cfg.backendConfig = &bc;
    // Session_Memory_Collect 在 Windows + MSVC 上可能让 createSession 长时间
    // 卡在静态内存回收；int8 模型 + 320x48 输入本身就把 RSS 压在 ~30 MiB，
    // 不依赖这个 mode，这里保持默认以避开该问题。
    // 诊断：与旧版逐字节相同的 104B POD ScheduleConfig（MSVC STL 布局若与
    // MNN.dll 编译时的 STL 不一致，官方 cfg 会让 createSession 卡死）。
    struct PodVec { const void* a, *b, *c; };
    struct PodBackend { int memory, power, precision; void* shared; };
    struct PodPath { PodVec inputs, outputs; int mode; int pad; };
    struct PodCfg {
        PodVec saveTensors;
        int type, numThread;
        PodPath path;
        int backupType, pad;
        PodBackend* backendConfig;
    };
    PodBackend pbc{2, 2, 2, nullptr};
    PodCfg pc{};
    pc.type = 0;
    pc.numThread = 1;
    pc.path.mode = 0;
    pc.backupType = 0;
    pc.backendConfig = &pbc;
    if (dbg) std::fprintf(stderr, "init: before createSession (POD cfg %zuB)\n", sizeof(pc));
    session_ = net_->createSession(*reinterpret_cast<const MNN::ScheduleConfig*>(&pc));
    if (!session_) return false;
    if (dbg) std::fprintf(stderr, "init: resizeTensor\n");
    auto* in = net_->getSessionInput(session_, nullptr);
    net_->resizeTensor(in, {1, CHANNELS, H, W});
    if (dbg) std::fprintf(stderr, "init: resizeSession\n");
    net_->resizeSession(session_);
    cur_w_ = W;
    if (dbg) std::fprintf(stderr, "init: host tensors\n");
    host_in_ = MNN::Tensor::createHostTensorFromDevice(in, false);
    host_out_ = MNN::Tensor::createHostTensorFromDevice(net_->getSessionOutput(session_, nullptr), false);
    if (dbg) std::fprintf(stderr, "init: done\n");

    std::ifstream f(dict_path);
    if (!f) return false;
    dict_.assign(65536, 0);
    int cls = 1;
    std::string line;
    while (std::getline(f, line)) {
        while (!line.empty() && (line.back() == '\r' || line.back() == '\n')) line.pop_back();
        const auto cps = utf8_codepoints(line);
        if (cps.size() == 1) dict_[cps[0]] = cls;
        ++cls;
    }
    return true;
}

bool RecEngine::run(const float* chw, int W) {
    if (!ready() || W <= 0 || W > RecEngine::W) return false;
    if (W != cur_w_) {
        auto* in0 = net_->getSessionInput(session_, nullptr);
        net_->resizeTensor(in0, {1, CHANNELS, H, W});
        net_->resizeSession(session_);
        host_in_ = MNN::Tensor::createHostTensorFromDevice(in0, false);
        host_out_ = MNN::Tensor::createHostTensorFromDevice(net_->getSessionOutput(session_, nullptr), false);
        cur_w_ = W;
    }
    auto* in = net_->getSessionInput(session_, nullptr);
    std::copy(chw, chw + (size_t)CHANNELS * H * W, host_in_->host<float>());
    in->copyFromHostTensor(host_in_.get());
    if (net_->runSession(session_) != MNN::NO_ERROR) return false;
    auto* o = net_->getSessionOutput(session_, nullptr);
    return o->copyToHostTensor(host_out_.get());
}

const float* RecEngine::last_probs(int& T, int& C) const {
    if (!ready() || !host_out_) return nullptr;
    auto* o = net_->getSessionOutput(session_, nullptr);
    T = o->length(1);
    C = o->length(2);
    return host_out_->host<float>();
}

bool RecEngine::encode_name(const std::string& utf8_name, std::vector<int>& ids) const {
    ids.clear();
    const auto cps = utf8_codepoints(utf8_name);
    if (cps.empty()) return false;
    for (uint16_t cp : cps) {
        if (cp >= dict_.size() || dict_[cp] == 0) return false;
        ids.push_back(dict_[cp]);
    }
    return true;
}

double RecEngine::ctc_score(const float* probs, int T, int C,
                            const std::vector<int>& ids) const {
    if (ids.empty() || T <= 0 || C <= 0) return -1e9;
    // 扩展序列：0, c0, 0, c1, 0, ...
    std::vector<int> ext;
    ext.reserve(ids.size() * 2 + 1);
    ext.push_back(0);
    for (int id : ids) { ext.push_back(id); ext.push_back(0); }
    const int S = static_cast<int>(ext.size());
    constexpr double NEG = -1e30;
    std::vector<double> a(S, NEG), na(S, NEG);
    auto lp = [&](int t, int cls) -> double {
        if (cls < 0 || cls >= C) return NEG;  // cls==0 是 CTC blank，合法
        const float p = probs[(size_t)t * (size_t)C + (size_t)cls];
        return std::log(std::max(p, 1e-12f));
    };
    a[0] = lp(0, 0);
    if (S > 1) a[1] = lp(0, ext[1]);
    for (int t = 1; t < T; ++t) {
        std::fill(na.begin(), na.end(), NEG);
        const double lt = lp(t, ext[0]);
        for (int s = 0; s < S; ++s) {
            double best = a[s];
            if (s >= 1) best = std::max(best, a[s - 1]);
            if (s >= 2 && ext[s] != 0 && ext[s] != ext[s - 2])
                best = std::max(best, a[s - 2]);
            if (best > NEG / 2) na[s] = best + lp(t, ext[s]);
        }
        (void)lt;
        a.swap(na);
    }
    double end = a[S - 1];
    if (S >= 2) {
        const double v = a[S - 2];
        const double m = std::max(end, v);
        end = m + std::log(std::exp(end - m) + std::exp(v - m));
    }
    return end / static_cast<double>(ids.size());
}

}  // namespace ocr_mnn
