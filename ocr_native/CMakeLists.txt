cmake_minimum_required(VERSION 3.16)
project(ocr_prep LANGUAGES CXX)

# 纯 C++17 标准库实现：不依赖 OpenCV 头文件/动态库，跨平台零额外构建依赖。
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/bin")
foreach(_cfg RELEASE DEBUG RELWITHDEBINFO MINSIZEREL)
    set(CMAKE_RUNTIME_OUTPUT_DIRECTORY_${_cfg} "${CMAKE_CURRENT_SOURCE_DIR}/bin")
endforeach()

add_library(ocr_prep_lib STATIC
    src/image.cpp
    src/integral.cpp
    src/filters.cpp
    src/geometry.cpp
    src/pipeline.cpp
)
target_include_directories(ocr_prep_lib PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")

add_executable(ocr_prep src/main.cpp)
target_link_libraries(ocr_prep PRIVATE ocr_prep_lib)

enable_testing()
add_executable(ocr_prep_test tests/test_ocr_prep.cpp)
target_link_libraries(ocr_prep_test PRIVATE ocr_prep_lib)
add_test(NAME ocr_prep_test COMMAND ocr_prep_test)

if(MSVC)
    target_compile_options(ocr_prep_lib PRIVATE /O2 /W3)
else()
    target_compile_options(ocr_prep_lib PRIVATE -O2 -Wall -Wextra)
endif()
