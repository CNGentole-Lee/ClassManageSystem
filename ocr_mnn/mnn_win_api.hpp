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

#include <cstddef>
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

/// MSVC ScheduleConfig::Path 布局：两个 24B vector + 4B mode + 4B 尾部填充 = 56B。
/// 必须保持嵌套结构体，不能把 mode 与后续字段拍平，否则编译器会少塞 4 字节填充。
struct WinPath {
    WinVec inputs;
    WinVec outputs;
    int mode = 0;                  // Path::Op
};

/// MSVC ScheduleConfig 完整布局（见 Interpreter.hpp 成员顺序，总计 104B）。
struct WinScheduleConfig {
    WinVec saveTensors;            // 0..24  vector<string>
    int type = 0;                  // 24..28 MNN_FORWARD_CPU
    int numThread = 1;             // 28..32
    WinPath path;                  // 32..88  (56B)
    int backupType = 0;            // 88..92  MNN_FORWARD_CPU
    WinBackendConfig* backendConfig = nullptr;  // 96..104
};
static_assert(sizeof(WinPath) == 56, "MSVC ScheduleConfig::Path layout mismatch");
static_assert(sizeof(WinScheduleConfig) == 104, "MSVC ScheduleConfig layout mismatch");
static_assert(offsetof(WinScheduleConfig, backupType) == 88, "MSVC backupType offset mismatch");
static_assert(offsetof(WinScheduleConfig, backendConfig) == 96, "MSVC backendConfig offset mismatch");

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
// C++ 构造函数不分配对象：调用方须先为 sizeof(MNN::Tensor) 分配内存作为 self(RCX)。
MnnTensor* mnn_tensor_ctor(MnnTensor* self, const MnnTensor* src, int dimType, bool allocMemory)
    asm("??0Tensor@MNN@@QEAA@PEBV01@W4DimensionType@01@_N@Z");
bool mnn_tensor_copyFromHost(MnnTensor* t, const MnnTensor* host)
    asm("?copyFromHostTensor@Tensor@MNN@@QEAA_NPEBV12@@Z");
bool mnn_tensor_copyToHost(const MnnTensor* t, MnnTensor* host)
    asm("?copyToHostTensor@Tensor@MNN@@QEBA_NPEAV12@@Z");

}  // namespace ocr_mnn
