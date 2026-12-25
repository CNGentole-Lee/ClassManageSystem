// Copyright 2026 ClassManageSystem contributors
// Licensed under the Apache License, Version 2.0 — see ../LICENSE
// Windows 专用：用 asm 标签把函数符号直接绑定到 MNN.dll 的 MSVC 修饰导出，
// 绕开 mingw(C++ GNU 修饰) 与 MSVC(C++ MSVC 修饰) 无法互链的问题。
//
// 注意：
//  * ScheduleConfig / BackendConfig 在此按 MSVC STL 的内存布局手工复刻
//    （std::string=32B、std::vector=24B 三指针），不引入 STL 类型。
//  * 引擎/会话/宿主张量按设计在进程退出时由系统回收（CLI 一次性进程，不主动析构），
//    避免跨 CRT 的 operator delete 堆不匹配。
#pragma once

#include <cstdint>

namespace ocr_mnn {

using MnnNet = void;
using MnnSession = void;
using MnnTensor = void;

/// MSVC std::vector<T> 的二进制布局（release：3 指针；空向量全 0 合法）。
struct WinVec {
    const void* first = nullptr;
    const void* last = nullptr;
    const void* end = nullptr;
};

/// MSVC std::string 的二进制布局（32 字节；SSO 缓冲 16B + size + capacity）。
struct WinString {
    char buf[16] = {};
    std::uint64_t size = 0;
    std::uint64_t capacity = 15;
};

/// MSVC BackendConfig 布局（纯 POD）。
struct WinBackendConfig {
    int memory = 2;      // Memory_Low
    int power = 2;       // Power_Low
    int precision = 2;   // Precision_Low
    void* sharedContext = nullptr;
};

/// MSVC ScheduleConfig 布局（见 Interpreter.hpp 成员顺序）。
struct WinScheduleConfig {
    WinVec saveTensors;            // vector<string>
    int type = 0;                  // MNN_FORWARD_CPU
    int numThread = 1;
    WinVec pathInputs;             // vector<string>
    WinVec pathOutputs;            // vector<string>
    int pathMode = 0;              // Path::Op
    int backupType = 0;            // MNN_FORWARD_CPU
    WinBackendConfig* backendConfig = nullptr;
};

// ---- MNN.dll 导出绑定（符号经 ocr_mnn/mnn_bridge.def 生成的导入库解析）----
MnnNet* mnn_createFromFile(const char* path)
    asm("?createFromFile@Interpreter@MNN@@SAPEAV12@PEBD@Z");
MnnSession* mnn_createSession(MnnNet* net, const WinScheduleConfig* cfg)
    asm("?createSession@Interpreter@MNN@@QEAAPEAVSession@2@AEBUScheduleConfig@2@@Z");
void mnn_resizeSession(MnnNet* net, MnnSession* sess)
    asm("?resizeSession@Interpreter@MNN@@QEAAXPEAVSession@2@@Z");
void mnn_resizeTensor(MnnNet* net, MnnTensor* t, const WinVec* shape)
    asm("?resizeTensor@Interpreter@MNN@@QEAAXPEAVTensor@2@AEBV?$vector@HV?$allocator@H@std@@@std@@@Z");
void mnn_setSessionMode(MnnNet* net, int mode)
    asm("?setSessionMode@Interpreter@MNN@@QEAAXW4SessionMode@12@@Z");
MnnTensor* mnn_getSessionInput(MnnNet* net, const MnnSession* sess, const char* name)
    asm("?getSessionInput@Interpreter@MNN@@QEAAPEAVTensor@2@PEBVSession@2@PEBD@Z");
MnnTensor* mnn_getSessionOutput(MnnNet* net, const MnnSession* sess, const char* name)
    asm("?getSessionOutput@Interpreter@MNN@@QEAAPEAVTensor@2@PEBVSession@2@PEBD@Z");
int mnn_runSession(const MnnNet* net, MnnSession* sess)
    asm("?runSession@Interpreter@MNN@@QEBA?AW4ErrorCode@2@PEAVSession@2@@Z");
MnnTensor* mnn_tensor_ctor(const MnnTensor* src, int dimType, bool allocMemory)
    asm("??0Tensor@MNN@@QEAA@PEBV01@W4DimensionType@01@_N@Z");
bool mnn_tensor_copyFromHost(MnnTensor* t, const MnnTensor* host)
    asm("?copyFromHostTensor@Tensor@MNN@@QEAA_NPEBV12@@Z");
bool mnn_tensor_copyToHost(const MnnTensor* t, MnnTensor* host)
    asm("?copyToHostTensor@Tensor@MNN@@QEBA_NPEAV12@@Z");

}  // namespace ocr_mnn
