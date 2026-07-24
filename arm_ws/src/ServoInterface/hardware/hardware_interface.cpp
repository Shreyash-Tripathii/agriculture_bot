// Copyright 2023 ros2_control Development Team
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#include "ServoInterface/hardware_interface.hpp"
#include <string>
#include <vector>
#include <cmath>
namespace ServoInterface
{

CallbackReturn RobotSystem::on_init(
  const hardware_interface::HardwareComponentInterfaceParams & params)
{
  if (hardware_interface::SystemInterface::on_init(params) != CallbackReturn::SUCCESS)
  {
    return CallbackReturn::ERROR;
  }

  // Retrieve serial communication parameters from the URDF <hardware> tag
  if (info_.hardware_parameters.count("device") > 0) {
    cfg_.port_ = info_.hardware_parameters["device"];
  }
  if (info_.hardware_parameters.count("baud_rate") > 0) {
    cfg_.baud_rate_ = std::stoi(info_.hardware_parameters["baud_rate"]);
  }
  if (info_.hardware_parameters.count("timeout_ms") > 0) {
    cfg_.timeout_ms_ = std::stoi(info_.hardware_parameters["timeout_ms"]);
  }

  return hardware_interface::CallbackReturn::SUCCESS;
}

CallbackReturn RobotSystem::on_configure(const rclcpp_lifecycle::State & /*previous_state*/)
{
  // Reset values always when configuring hardware
  for (const auto & [name, descr] : joint_state_interfaces_)
  {
    set_state(name, 0.0);
  }
  for (const auto & [name, descr] : joint_command_interfaces_)
  {
    set_command(name, 0.0);
  }
  // Connect to the Arduino
  comms_.connect(cfg_.port_, cfg_.baud_rate_, cfg_.timeout_ms_);
  if (!comms_.connected())
  {
    // You might want to use RCLCPP_ERROR here in a real production environment
    return CallbackReturn::ERROR;
  }

  return CallbackReturn::SUCCESS;
}

// Optional but highly recommended: gracefully disconnect when deactivating/cleaning up
CallbackReturn RobotSystem::on_cleanup(const rclcpp_lifecycle::State & /*previous_state*/)
{
  if (comms_.connected()) {
    comms_.disconnect();
  }
  return CallbackReturn::SUCCESS;
}

return_type RobotSystem::read(const rclcpp::Time & /*time*/, const rclcpp::Duration & period)
{
  // 1. Read the current servo values (in degrees) from the Arduino
  int val_1 = 0, val_2 = 0, val_3 = 0, val_4 = 0;
  comms_.read_servo_values(val_1, val_2, val_3, val_4);

  // Store in an array to easily iterate alongside info_.joints
  int current_angles_deg[4] = {val_1, val_2, val_3, val_4};

  // 2. Process each joint
  for (std::size_t i = 0; i < info_.joints.size() && i < 4; i++)
  {
    const auto name_vel = info_.joints[i].name + "/" + hardware_interface::HW_IF_VELOCITY;
    const auto name_pos = info_.joints[i].name + "/" + hardware_interface::HW_IF_POSITION;

    // Convert Arduino degrees (0 to 180) to ROS radians
    double current_pos_rad = current_angles_deg[i] * (M_PI / 180.0);
    
    // Fetch the old position from the state interface before we overwrite it
    double previous_pos_rad = get_state(name_pos);

    // Calculate velocity: v = (d_pos) / dt
    double velocity_rad_s = (current_pos_rad - previous_pos_rad) / period.seconds();

    // Update the state interfaces
    set_state(name_pos, current_pos_rad);
    set_state(name_vel, velocity_rad_s);
  }
  
  return return_type::OK;
}

return_type RobotSystem::write(const rclcpp::Time &, const rclcpp::Duration &)
{
  int cmd_angles_deg[4] = {90, 90, 90, 90}; // Default to center

  // 1. Read commanded positions from ROS controllers
  for (std::size_t i = 0; i < info_.joints.size() && i < 4; i++)
  {
    const auto name_pos = info_.joints[i].name + "/" + hardware_interface::HW_IF_POSITION;
    
    // Command is in radians
    double cmd_rad = get_command(name_pos);

    // Convert ROS radians to Arduino degrees
    int cmd_deg = static_cast<int>(std::round(cmd_rad * (180.0 / M_PI)));

    // Clamp values to safe servo ranges (0 to 180) to avoid hardware damage
    if (cmd_deg < 0) cmd_deg = 0;
    if (cmd_deg > 180) cmd_deg = 180;

    cmd_angles_deg[i] = cmd_deg;
  }

  // 2. Send the values to the Arduino
  comms_.set_servo_values(cmd_angles_deg[0], cmd_angles_deg[1], cmd_angles_deg[2], cmd_angles_deg[3]);

  return return_type::OK;
}

}  // namespace ServoInterface

#include "pluginlib/class_list_macros.hpp"

PLUGINLIB_EXPORT_CLASS(
  ServoInterface::RobotSystem, hardware_interface::SystemInterface)
