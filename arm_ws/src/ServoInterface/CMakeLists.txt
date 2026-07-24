cmake_minimum_required(VERSION 3.16)
project(ServoInterface LANGUAGES CXX)

find_package(ros2_control_cmake REQUIRED)
set_compiler_options()
export_windows_symbols()

# find dependencies
set(HW_IF_INCLUDE_DEPENDS
  pluginlib
  hardware_interface
)
# Specify the required version of ros2_control
find_package(controller_manager 4.0.0)
# Handle the case where the required version is not found
if(NOT controller_manager_FOUND)
  message(FATAL_ERROR "ros2_control version 4.0.0 or higher is required. "
  "Are you using the correct branch of the ros2_control_demos repository?")
endif()

# find dependencies
find_package(backward_ros REQUIRED)
find_package(ament_cmake REQUIRED)
foreach(Dependency IN ITEMS ${HW_IF_INCLUDE_DEPENDS})
  find_package(${Dependency} REQUIRED)
endforeach()

add_library(
  ServoInterface
  SHARED
  hardware/hardware_interface.cpp
)

target_compile_features(ServoInterface PUBLIC cxx_std_17)
target_include_directories(ServoInterface PUBLIC
$<BUILD_INTERFACE:${PROJECT_SOURCE_DIR}/hardware/include>
$<INSTALL_INTERFACE:include/ServoInterface>
)
target_link_libraries(ServoInterface PUBLIC
  hardware_interface::hardware_interface
  pluginlib::pluginlib
  realtime_tools::realtime_tools
  serial
)

# Export hardware plugins
pluginlib_export_plugin_description_file(hardware_interface ServoInterface.xml)

# INSTALL
install(
  DIRECTORY hardware/include/
  DESTINATION include/ServoInterface
)

install(TARGETS ServoInterface
  EXPORT export_ServoInterface
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

## EXPORTS
ament_export_targets(export_ServoInterface HAS_LIBRARY_TARGET)
ament_export_dependencies(${HW_IF_INCLUDE_DEPENDS})
ament_package()
