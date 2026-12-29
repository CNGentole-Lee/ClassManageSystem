cmake_minimum_required(VERSION 3.16)
project(ocr_mnn_cli LANGUAGES CXX)

# Windows MSVC 构建：与 MNN.dll（MSVC /MD）同工具链，消除跨 CRT/ABI 崩溃。
# 依赖：
#   * include/MNN/*.hpp —— MNN 3.6.0 官方头文件（Apache-2.0，随仓库）
#   * MNN.dll           —— MNN 3.6.0 官方 Windows x64 DLL（随仓库）
#   * mnn_msvc.def      —— MSVC 修饰名导出表，由 MSVC lib.exe 生成 MNN.lib
#   * JPEG_ROOT         —— libjpeg-turbo 3.1.0 VC64 安装前缀（CI 固定版本下载）
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(NOT DEFINED JPEG_ROOT OR NOT EXISTS "${JPEG_ROOT}/include/jpeglib.h")
    message(FATAL_ERROR "JPEG_ROOT must point to a libjpeg-turbo VC64 install containing include/jpeglib.h")
endif()

add_custom_command(
    OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/MNN.lib"
    COMMAND lib.exe /nologo /machine:x64
            /def:"${CMAKE_CURRENT_SOURCE_DIR}/mnn_msvc.def"
            /out:"${CMAKE_CURRENT_BINARY_DIR}/MNN.lib"
    DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/mnn_msvc.def"
    COMMENT "Generate MSVC import library MNN.lib from mnn_msvc.def")
add_custom_target(mnn_import_lib DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/MNN.lib")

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
target_link_libraries(ocr_mnn_cli PRIVATE
    "${JPEG_ROOT}/lib/jpeg.lib"
    "${CMAKE_CURRENT_BINARY_DIR}/MNN.lib"
    ole32
    uuid)
set_target_properties(ocr_mnn_cli PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/bin")
add_dependencies(ocr_mnn_cli mnn_import_lib)
foreach(_cfg RELEASE DEBUG RELWITHDEBINFO MINSIZEREL)
    set_target_properties(ocr_mnn_cli PROPERTIES
        RUNTIME_OUTPUT_DIRECTORY_${_cfg} "${CMAKE_CURRENT_SOURCE_DIR}/bin")
endforeach()
