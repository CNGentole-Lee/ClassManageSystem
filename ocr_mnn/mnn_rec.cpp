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
#ifdef _WIN32
    net_ = mnn_createFromFile(model_path.c_str());
    if (!net_) return false;
    backend_ = WinBackendConfig{};
    sched_ = WinScheduleConfig{};
    sched_.backendConfig = &backend_;
    mnn_setSessionMode(net_, 10);  // Session_Memory_Collect
    session_ = mnn_createSession(net_, &sched_);
    if (!session_) return false;
    in_ = mnn_getSessionInput(net_, session_, nullptr);
    shape_data_[0] = 1; shape_data_[1] = CHANNELS; shape_data_[2] = H; shape_data_[3] = W;
    shape_ = WinVec{shape_data_, shape_data_ + 4, shape_data_ + 4};
    mnn_resizeTensor(net_, in_, &shape_);
    mnn_resizeSession(net_, session_);
    cur_w_ = W;
    out_ = mnn_getSessionOutput(net_, session_, nullptr);
    host_in_ = reinterpret_cast<MnnTensorT*>(
        mnn_tensor_ctor(static_cast<MnnTensor*>(::operator new(sizeof(MnnTensorT))),
                        in_, kDimCaffe, true));
    host_out_ = reinterpret_cast<MnnTensorT*>(
        mnn_tensor_ctor(static_cast<MnnTensor*>(::operator new(sizeof(MnnTensorT))),
                        out_, kDimCaffe, true));
    if (!host_in_ || !host_out_) return false;
#else
    net_.reset(MNN::Interpreter::createFromFile(model_path.c_str()));
    if (!net_) return false;
    MNN::ScheduleConfig cfg;
    cfg.type = MNN_FORWARD_CPU;
    cfg.numThread = 1;
    MNN::BackendConfig bc;
    bc.memory = MNN::BackendConfig::Memory_Low;
    bc.power = MNN::BackendConfig::Power_Low;
    bc.precision = MNN::BackendConfig::Precision_Low;
    cfg.backendConfig = &bc;
    net_->setSessionMode(MNN::Interpreter::Session_Memory_Collect);
    session_ = net_->createSession(cfg);
    if (!session_) return false;
    auto* in = net_->getSessionInput(session_, nullptr);
    net_->resizeTensor(in, {1, CHANNELS, H, W});
    net_->resizeSession(session_);
    cur_w_ = W;
    host_in_.reset(new MNN::Tensor(in, MNN::Tensor::CAFFE));
    host_out_.reset(new MNN::Tensor(net_->getSessionOutput(session_, nullptr), MNN::Tensor::CAFFE));
#endif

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
#ifdef _WIN32
        shape_data_[3] = W;
        shape_ = WinVec{shape_data_, shape_data_ + 4, shape_data_ + 4};
        mnn_resizeTensor(net_, in_, &shape_);
        mnn_resizeSession(net_, session_);
        out_ = mnn_getSessionOutput(net_, session_, nullptr);
        host_in_ = reinterpret_cast<MnnTensorT*>(
            mnn_tensor_ctor(static_cast<MnnTensor*>(::operator new(sizeof(MnnTensorT))),
                            in_, kDimCaffe, true));
        host_out_ = reinterpret_cast<MnnTensorT*>(
            mnn_tensor_ctor(static_cast<MnnTensor*>(::operator new(sizeof(MnnTensorT))),
                            out_, kDimCaffe, true));
#else
        auto* in0 = net_->getSessionInput(session_, nullptr);
        net_->resizeTensor(in0, {1, CHANNELS, H, W});
        net_->resizeSession(session_);
        host_in_.reset(new MNN::Tensor(in0, MNN::Tensor::CAFFE));
        host_out_.reset(new MNN::Tensor(net_->getSessionOutput(session_, nullptr), MNN::Tensor::CAFFE));
#endif
        cur_w_ = W;
    }
#ifdef _WIN32
    std::copy(chw, chw + (size_t)CHANNELS * H * W, host_in_->host<float>());
    if (!mnn_tensor_copyFromHost(in_, reinterpret_cast<MnnTensor*>(host_in_))) return false;
    if (mnn_runSession(net_, session_) != 0) return false;
    return mnn_tensor_copyToHost(reinterpret_cast<MnnTensor*>(out_),
                                 reinterpret_cast<MnnTensor*>(host_out_));
#else
    auto* in = net_->getSessionInput(session_, nullptr);
    std::copy(chw, chw + (size_t)CHANNELS * H * W, host_in_->host<float>());
    in->copyFromHostTensor(host_in_.get());
    if (net_->runSession(session_) != MNN::NO_ERROR) return false;
    auto* o = net_->getSessionOutput(session_, nullptr);
    return o->copyToHostTensor(host_out_.get());
#endif
}

const float* RecEngine::last_probs(int& T, int& C) const {
    if (!ready() || !host_out_) return nullptr;
#ifdef _WIN32
    const auto* o = reinterpret_cast<const MnnTensorT*>(out_);
#else
    auto* o = net_->getSessionOutput(session_, nullptr);
#endif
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
