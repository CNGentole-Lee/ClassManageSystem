// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
// 非 JPEG 回退解码（macOS ImageIO）；JPEG 走 libjpeg DCT 缩放以免 50MB 峰值。
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>
#import <CoreGraphics/CoreGraphics.h>

#include "image_decode_fast.hpp"

namespace ocr_mnn {

bool decode_gray_fallback(const std::string& path, int max_width,
                          int& width, int& height, std::vector<uint8_t>& gray) {
    @autoreleasepool {
        NSURL* url = [NSURL fileURLWithPath:@(path.c_str())];
        CGImageSourceRef src = CGImageSourceCreateWithURL((__bridge CFURLRef)url,
            (__bridge CFDictionaryRef)@{(__bridge NSString*)kCGImageSourceShouldCache: @NO});
        if (!src) return false;
        CGImageRef im = CGImageSourceCreateImageAtIndex(src, 0, nullptr);
        CFRelease(src);
        if (!im) return false;
        const size_t ow = CGImageGetWidth(im), oh = CGImageGetHeight(im);
        const double scale = (max_width > 0 && ow > (size_t)max_width)
                           ? (double)max_width / (double)ow : 1.0;
        width = std::max(1, (int)(ow * scale));
        height = std::max(1, (int)(oh * scale));
        const size_t stride = (size_t)width * 4;
        std::vector<uint8_t> rgba(stride * (size_t)height, 255);
        CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
        CGContextRef ctx = CGBitmapContextCreate(rgba.data(), (size_t)width, (size_t)height,
                                                 8, stride, cs,
                                                 kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big);
        CGColorSpaceRelease(cs);
        if (!ctx) { CGImageRelease(im); return false; }
        CGContextSetInterpolationQuality(ctx, kCGInterpolationHigh);
        CGContextDrawImage(ctx, CGRectMake(0, 0, (size_t)width, (size_t)height), im);
        CGContextRelease(ctx);
        CGImageRelease(im);
        gray.resize((size_t)width * (size_t)height);
        for (size_t i = 0; i < gray.size(); ++i) {
            const uint8_t r = rgba[i * 4], g = rgba[i * 4 + 1], b = rgba[i * 4 + 2];
            gray[i] = (uint8_t)((77u * r + 150u * g + 29u * b + 128u) >> 8);
        }
        return true;
    }
}

}  // namespace ocr_mnn
