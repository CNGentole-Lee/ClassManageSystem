// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
// 非 JPEG 回退解码（Windows WIC）；JPEG 走 libjpeg DCT 缩放以免大图解码峰值。
#include "image_decode_fast.hpp"

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX  // windows.h 的 min/max 宏会破坏 std::max/std::min
#include <windows.h>
#include <wincodec.h>
#include <algorithm>
#include <vector>

namespace ocr_mnn {

bool decode_gray_fallback(const std::string& path, int max_width,
                          int& width, int& height, std::vector<uint8_t>& gray) {
    // WIC 依赖 COM：未 CoInitialize 时 CoCreateInstance 直接失败。
    HRESULT com_hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    struct ComGuard {
        bool initialized;
        ~ComGuard() { if (initialized) CoUninitialize(); }
    } com_guard{SUCCEEDED(com_hr) || com_hr == RPC_E_CHANGED_MODE};
    IWICImagingFactory* factory = nullptr;
    IWICBitmapDecoder* decoder = nullptr;
    IWICBitmapFrameDecode* frame = nullptr;
    IWICFormatConverter* conv = nullptr;
    HRESULT hr = CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER,
                                  IID_PPV_ARGS(&factory));
    int w = 0, h = 0;
    std::vector<uint8_t> buf;
    if (SUCCEEDED(hr)) {
        std::wstring wide(path.begin(), path.end());
        hr = factory->CreateDecoderFromFilename(wide.c_str(), nullptr, GENERIC_READ,
                                                WICDecodeMetadataCacheOnDemand, &decoder);
    }
    if (SUCCEEDED(hr)) hr = decoder->GetFrame(0, &frame);
    if (SUCCEEDED(hr)) {
        UINT fw = 0, fh = 0;
        hr = frame->GetSize(&fw, &fh);
        w = static_cast<int>(fw);
        h = static_cast<int>(fh);
        const double scale = (max_width > 0 && w > max_width) ? (double)max_width / w : 1.0;
        width = std::max(1, (int)(w * scale));
        height = std::max(1, (int)(h * scale));
        buf.assign((size_t)width * (size_t)height, 255);
        hr = factory->CreateFormatConverter(&conv);
        if (SUCCEEDED(hr))
            hr = conv->Initialize(frame, GUID_WICPixelFormat8bppGray, WICBitmapDitherTypeNone,
                                  nullptr, 0.0, WICBitmapPaletteTypeCustom);
        if (SUCCEEDED(hr)) {
            IWICBitmapScaler* scaler = nullptr;
            hr = factory->CreateBitmapScaler(&scaler);
            if (SUCCEEDED(hr)) {
                hr = scaler->Initialize(conv, (UINT)width, (UINT)height, WICBitmapInterpolationModeFant);
                if (SUCCEEDED(hr)) hr = scaler->CopyPixels(nullptr, (UINT)width,
                                                          (UINT)((size_t)width * (size_t)height), buf.data());
                scaler->Release();
            }
        }
    }
    if (conv) conv->Release();
    if (frame) frame->Release();
    if (decoder) decoder->Release();
    if (factory) factory->Release();
    if (FAILED(hr)) return false;
    gray.swap(buf);
    return true;
}

}  // namespace ocr_mnn
