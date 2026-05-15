cmake_minimum_required(VERSION 3.20)

project(ais_native LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

add_library(ais_core
    cpp/src/backtest/BacktestEngine.cpp
    cpp/src/portfolio/Optimizer.cpp
    cpp/src/portfolio/Report.cpp
)

target_include_directories(ais_core
    PUBLIC
        cpp/include
)

find_package(pybind11 CONFIG QUIET)

if(NOT pybind11_FOUND)
    set(_AIS_VENV_PYTHON "${CMAKE_SOURCE_DIR}/.venv/bin/python")
    if(EXISTS "${_AIS_VENV_PYTHON}")
        set(Python_EXECUTABLE "${_AIS_VENV_PYTHON}" CACHE FILEPATH "AIS Python interpreter" FORCE)
    endif()

    find_package(Python COMPONENTS Interpreter Development.Module QUIET)
    if(Python_Interpreter_FOUND)
        execute_process(
            COMMAND "${Python_EXECUTABLE}" -m pybind11 --cmakedir
            OUTPUT_VARIABLE _AIS_PYBIND11_CMAKE_DIR
            OUTPUT_STRIP_TRAILING_WHITESPACE
            ERROR_QUIET
        )
        if(_AIS_PYBIND11_CMAKE_DIR)
            set(pybind11_DIR "${_AIS_PYBIND11_CMAKE_DIR}" CACHE PATH "pybind11 CMake directory" FORCE)
            find_package(pybind11 CONFIG QUIET)
        endif()
    endif()
endif()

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
