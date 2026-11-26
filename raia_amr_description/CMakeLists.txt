cmake_minimum_required(VERSION 3.8)
project(raia_amr_description)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY urdf launch config worlds maps sounds web
  DESTINATION share/${PROJECT_NAME}
)

install(
  PROGRAMS
    raia_state_manager.py
    cmd_vel_mux.py
    navigation_manager.py
    mission_narrator.py
    run_mission.py
    worker_patrol.py
    web_server.py
    manual_teleop.py
    apply_fixed_obstacles_and_keepout.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
