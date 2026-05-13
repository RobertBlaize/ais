cmake_minimum_required(VERSION 3.20)

project(ais_native LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

add_library(ais_core
    cpp/src/portfolio/Optimizer.cpp
    cpp/src/portfolio/Report.cpp
)

target_include_directories(ais_core
    PUBLIC
        cpp/include
)

find_package(pybind11 CONFIG QUIET)

if(pybind11_FOUND)
    pybind11_add_module(_ais_native
        cpp/bindings/portfolio_bindings.cpp
    )

    target_link_libraries(_ais_native
        PRIVATE
            ais_core
    )

    install(TARGETS _ais_native LIBRARY DESTINATION ais)
endif()
