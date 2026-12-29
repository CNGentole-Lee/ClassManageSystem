cmake_minimum_required(VERSION 3.16)
project(ocr_mnn_cli LANGUAGES CXX)

# Windows MSVC 构建：与 MNN.dll（MSVC /MD）同工具链，消除跨 CRT/ABI 崩溃。
# 依赖：
#   * include/MNN/*.hpp —— MNN 3.6.0 官方头文件（Apache-2.0，随仓库）
#   * MNN.dll           —— MNN 3.6.0 官方 Windows x64 DLL（随仓库）
#   * lib/MNN.lib       —— 官方 3.6.0 Dynamic/MD 导入库（与 MNN.dll 同源）
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(ocr_mnn_cli
    main.cpp
    pipeline.cpp
    mnn_rec.cpp
    names_file.cpp
    image_decode_fast.cpp
    image_decode_win.cpp)
target_include_directories(ocr_mnn_cli PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/include"
    "${JPEG_ROOT}/include")
# 静态链接 MNN（同一 MSVC 工具链把 MNN 全部代码链入 exe），
# 彻底消除跨 DLL 的 C++ ABI / CRT / 初始化边界问题。
# CI 下载官方 MNN 3.5.0 cpu_opencl SDK 并固定 SHA-256 后传入静态库路径。
if(NOT DEFINED MNN_STATIC_LIB OR NOT EXISTS "${MNN_STATIC_LIB}")
    message(FATAL_ERROR "MNN_STATIC_LIB must point to the official Static/MD/MNN.lib")
endif()
target_link_libraries(ocr_mnn_cli PRIVATE
    "${MNN_STATIC_LIB}"
    ole32
    uuid
    ws2_32
    shlwapi)
set_target_properties(ocr_mnn_cli PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/bin")
foreach(_cfg RELEASE DEBUG RELWITHDEBINFO MINSIZEREL)
    set_target_properties(ocr_mnn_cli PROPERTIES
        RUNTIME_OUTPUT_DIRECTORY_${_cfg} "${CMAKE_CURRENT_SOURCE_DIR}/bin")
endforeach()
