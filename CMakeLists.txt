# == DO NOT EDIT THE FOLLOWING LINES for the Raspberry Pi Pico VS Code Extension to work ==
if(WIN32)
    set(USERHOME $ENV{USERPROFILE})
else()
    set(USERHOME $ENV{HOME})
endif()
set(sdkVersion 2.1.1)
set(toolchainVersion 14_2_Rel1)
set(picotoolVersion 2.1.1)
set(picoVscode ${USERHOME}/.pico-sdk/cmake/pico-vscode.cmake)
if (EXISTS ${picoVscode})
    include(${picoVscode})
endif()
# ====================================================================================
cmake_minimum_required(VERSION 3.13)

option(ADD_HPGL "Add HPGL plugin" OFF)
 # Note: WiFi and Ethernet cannot be enabled at the same time!
option(ADD_WIFI "Add WiFi networking" OFF)
option(ADD_ETHERNET "Add Ethernet networking" OFF)
option(ADD_BLUETOOTH "Add Bluetooth" OFF)
# Set LWIP_DIR below to the root path of lwIP sources when the following is set ON!
option(ADD_mDNS "Add mDNS service" OFF)
option(ADD_MQTT "Add MQTT client API" OFF)
#
option(AddMyPlugin "Add my_plugin.c to build" OFF)

# Select the correct board in VSCode, the following line will be updated accordingly
set(PICO_BOARD pico CACHE STRING "Board type")

include(pico_sdk_import.cmake)

if(ADD_WIFI OR ADD_ETHERNET)
    include(networking/CMakeLists.txt)
    include(webui/CMakeLists.txt)
    if(ADD_mDNS OR ADD_MQTT)
        set(LWIP_DIR ${PICO_SDK_PATH}/lib/lwip)
        include(${LWIP_DIR}/src/Filelists.cmake)
    endif()
endif()

include(grbl/CMakeLists.txt)
include(fatfs/CMakeLists.txt)
include(motors/CMakeLists.txt)
include(trinamic/CMakeLists.txt)
include(spindle/CMakeLists.txt)
include(sdcard/CMakeLists.txt)
include(keypad/CMakeLists.txt)
include(eeprom/CMakeLists.txt)
include(fans/CMakeLists.txt)
include(bluetooth/CMakeLists.txt)
include(embroidery/CMakeLists.txt)
include(plasma/CMakeLists.txt)
include(laser/CMakeLists.txt)
include(plugins/CMakeLists.txt)
if(ADD_HPGL)
    include(hpgl/CMakeLists.txt)
endif()

project(grblHAL)
pico_sdk_init()

if(AddMyPlugin)
    add_executable(grblHAL
    main.c
    driver.c
    serial.c
    usb_serial.c
    stdio_usb_descriptors.c
    driver_spindles.c
    flash.c
    i2c.c
    spi.c
    thcad2.c
    sr16_out.c
    ioports.c
    ioports_analog.c
    tmc_uart.c
    st3215.c
    rotary_table.c
    arm_guard.c
    arm_table.c
    my_plugin.c
    boards/pico_cnc.c
    boards/flexihal2350.c
    boards/btt_skr_pico_10.c
    boards/slblite.c
    littlefs/lfs.c
    littlefs/lfs_util.c
    littlefs_hal.c
    )
else()
    add_executable(grblHAL
    main.c
    driver.c
    serial.c
    usb_serial.c
    stdio_usb_descriptors.c
    driver_spindles.c
    flash.c
    i2c.c
    spi.c
    thcad2.c
    sr16_out.c
    ioports.c
    ioports_analog.c
    tmc_uart.c
    st3215.c
    rotary_table.c
    arm_guard.c
    arm_table.c
    boards/pico_cnc.c
    boards/flexihal2350.c
    boards/btt_skr_pico_10.c
    boards/slblite.c
    littlefs/lfs.c
    littlefs/lfs_util.c
    littlefs_hal.c
    )
endif()

pico_generate_pio_header(grblHAL ${CMAKE_CURRENT_LIST_DIR}/driverPIO.pio)

if(PICO_BOARD STREQUAL "pico" OR PICO_BOARD STREQUAL "pico_w")
target_compile_definitions(grblHAL PUBLIC RP_MCU=2040)
if(PICO_SDK_VERSION_STRING VERSION_GREATER_EQUAL "2.1.1")
target_compile_definitions(grblHAL PUBLIC PICO_USE_FASTEST_SUPPORTED_CLOCK=1)
endif()
else()
target_compile_definitions(grblHAL PUBLIC RP_MCU=2350)
endif()
target_compile_definitions(grblHAL PUBLIC RP2040)
# grbl/*.c sources #include "config.h" directly, which resolves to grbl/config.h
# (adjacent to the including file) rather than my_machine.h/driver.h - a #define
# in my_machine.h is invisible to them regardless of include order. Compile-time
# config that grbl core itself reads (not just driver.c) must go here instead.
option(ROBOT_ARM "4-joint robot arm (17HS15-1684S-PG27 joints on X/Y/Z/A + ST3215 gripper) instead of the X/Y/Z CNC + rotary table" ON)
if(ROBOT_ARM)
    # Joint-space machine: X = base, Y = shoulder, Z = elbow, A = wrist pitch, all in
    # degrees ("mm" on X/Y/Z is read as degrees). Cartesian IK is done on the host
    # (tools/arm_ik.py), grbl only sees joint angles.
    target_compile_definitions(grblHAL PUBLIC ROBOT_ARM=1)
    target_compile_definitions(grblHAL PUBLIC N_AXIS=4) # A uses the E0 driver, freed by dropping the rotary table.
    # arm_table.c (M104) puts step pulses on the A driver from outside the planner: needs hal.stepper.output_step
    # and claim_motor, which the driver only has with this.
    target_compile_definitions(grblHAL PUBLIC STEP_INJECT_ENABLE=1)
    # No reset / e-stop input: with four axes the SKR Pico map puts it on the SERVOS header (GPIO29), and that
    # header's +5V and GND feed the WiFi bridge (bridge/). The arm is stopped from the page or by its power switch.
    target_compile_definitions(grblHAL PUBLIC CONTROL_ENABLE=0)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_DIR_SIGNALS_INVERT_MASK=0) # Set per joint with $3 once wired.
    # Limit switches: COM + NO to GND on X/Y/Z-STOP. The board pulls the inputs up and the driver reads a high input as
    # triggered, so NO switches need their axes inverted ($5). A (J4) has no switch: its empty input is inverted too, so it reads released.
    target_compile_definitions(grblHAL PUBLIC DEFAULT_LIMIT_SIGNALS_INVERT_MASK=15)
    # 17HS15-1684S-PG27: 1.8 deg motor, 26+103/121:1 planetary gearbox, 16 microsteps (TMC2209 MRES)
    # -> 200 * 16 * 26.8512 / 360 = 238.678 steps per output degree.
    foreach(ax X Y Z A)
        target_compile_definitions(grblHAL PUBLIC DEFAULT_${ax}_STEPS_PER_MM=238.678f)
        target_compile_definitions(grblHAL PUBLIC DEFAULT_${ax}_MAX_RATE=1800.0f)    # deg/min (30 deg/s, ~134 rpm motor side, ~7.2 kHz step rate)
        target_compile_definitions(grblHAL PUBLIC DEFAULT_${ax}_ACCELERATION=60.0f)  # deg/s^2, gentle for a loaded arm
        # The motor current is the arm's torque fuse. At the rated 1.68 A the motor gives ~0.36 N*m,
        # x26.85 x ~0.8 = ~7.7 N*m at the joint - the gearbox allows ~3 N*m and the links are printed.
        # 700 mA stalls the joint at ~3.2 N*m (the gripper needs 1-1.2); 60 % of it holds ~1.9 N*m and
        # heats the motors a quarter as much as the old 1200 mA / 70 % did (the turret is PLA-CF).
        # Estimates from the datasheet figures, not measured: tune with $140-$143 / $210-$213.
        target_compile_definitions(grblHAL PUBLIC DEFAULT_${ax}_CURRENT=700.0f)      # mA RMS, motor rated 1.68 A
        target_compile_definitions(grblHAL PUBLIC TMC_${ax}_HOLD_CURRENT_PCT=60)     # holding torque against gravity
    endforeach()
    # Homing on the limit switches (cad/endstop_dims.py has the numbers these are copied from, cad/limits.py
    # the hardware). One switch per joint trips at both ends of its travel; as measured on the arm
    # (endstop_dims.py *_REAL, 2026-12-15): J1 +-171.65, J2 35.0/156.1, J3 -69.5/40.4 deg. J2 and J3 home together, towards + (arm up and back, away from the table): at the
    # same rate the angle between the links doesn't change until one of them is home, and from there it
    # only moves towards its value at the home pose - no folding or over-stretching on the way, whatever
    # the starting pose. J1 after them. Machine zero is the + trip point, the working range ends 6 deg
    # (pull-off: the switches let go up to 4.5 deg back from their click) short of it and 2 deg short of the
    # other trip point: travel = span + 6 - 2.
    target_compile_definitions(grblHAL PUBLIC DEFAULT_X_MAX_TRAVEL=347.3f)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_Y_MAX_TRAVEL=125.1f)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_Z_MAX_TRAVEL=113.9f)
    # arm_guard.c: the joint angles at the home trip points (J2_REAL[1], J3_REAL[1]) for the link angle check
    target_compile_definitions(grblHAL PUBLIC ARM_J2_HOME_DEG=156.1f)
    target_compile_definitions(grblHAL PUBLIC ARM_J3_HOME_DEG=40.4f)
    # $22=1: homing on; no single-axis homing (J2 and J3 must go together). NOT required after power-up
    # (init lock): an unpowered arm drops onto its switches, the guard refuses to home from a switch whose
    # end it doesn't know, and with the lock grbl refuses $X and jogging until homed - no way out (tried).
    # $21=5: hard limits, J4 left out. $20=1: soft limits.
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_ENABLE=1)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HARD_LIMIT_ENABLE=1)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_SOFT_LIMIT_ENABLE=1)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_A_MAX_TRAVEL=360.0f)       # J4 has no switch
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_DIR_MASK=0)         # all towards +
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_CYCLE_0=6)          # $44: J2 + J3 together
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_CYCLE_1=1)          # $45: then J1
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_CYCLE_2=0)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_SEEK_RATE=600.0f)   # deg/min, the same for every joint
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_FEED_RATE=60.0f)
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HOMING_PULLOFF=6.0f)       # deg: the J2 switch needs 4.5 to let go
    target_compile_definitions(grblHAL PUBLIC DEFAULT_HARD_LIMITS_DISABLE_FOR_ROTARY=1) # A (J4): nothing on E0-STOP
    # StallGuard4 (arm_guard.c) only works in StealthChop.
    target_compile_definitions(grblHAL PUBLIC TMC_STEALTHCHOP=1)
    # The PG27 gearbox is back-drivable: an unpowered arm falls. Keep the drivers
    # enabled after every move (255 = never disable on idle)...
    target_compile_definitions(grblHAL PUBLIC DEFAULT_STEPPER_IDLE_LOCK_TIME=255)
    # ...and after an alarm too: st_go_idle() ignores the 255 when an alarm is pending (hard limit,
    # reset during a move, arm_guard trip) and switches off every axis not in $37 255 ms later.
    target_compile_definitions(grblHAL PUBLIC DEFAULT_STEPPER_DEENERGIZE_MASK=15)
else()
    target_compile_definitions(grblHAL PUBLIC DEFAULT_DIR_SIGNALS_INVERT_MASK=7) # Invert X/Y/Z direction (bits 0-2), read by grbl/settings.c to seed $3.
endif()
target_compile_definitions(grblHAL PUBLIC NEW_FATFS)
#target_compile_definitions(grblHAL PUBLIC LITTLEFS_ENABLE=1)

if(ADD_WIFI)
    target_compile_definitions(grblHAL PUBLIC WIFI_ENABLE=1)
    target_compile_definitions(grblHAL PUBLIC NDEBUG)
    target_sources(grblHAL PRIVATE
     wifi.c
    )
    target_link_libraries(grblHAL PRIVATE
     pico_cyw43_arch_lwip_poll
    )
endif()

if(ADD_ETHERNET)
    target_compile_definitions(grblHAL PUBLIC ETHERNET_ENABLE=1)
    target_compile_definitions(grblHAL PUBLIC CYW43_LWIP=0)
    target_compile_definitions(grblHAL PUBLIC LWIP_NOASSERT)
    include(networking/wiznet/CMakeLists.txt)
    target_sources(grblHAL PRIVATE
     w5x00_ll_driver.c
    )
    target_link_libraries(grblHAL PRIVATE
     wiznet
     pico_lwip
     pico_lwip_nosys
    )
endif()

if(ADD_WIFI OR ADD_ETHERNET)
    target_compile_definitions(grblHAL PUBLIC WEBUI_AUTO_REPORT_INTERVAL=0)
    if(ADD_mDNS)
        target_compile_definitions(grblHAL PUBLIC LWIP_IGMP=1)
        target_compile_definitions(grblHAL PUBLIC LWIP_NUM_NETIF_CLIENT_DATA=1)
        target_compile_definitions(grblHAL PUBLIC LWIP_MDNS_RESPONDER=1)
        target_compile_definitions(grblHAL PUBLIC MDNS_MAX_SERVICES=8)
        target_compile_definitions(grblHAL PUBLIC MDNS_ENABLE=1)
        target_sources(grblHAL PRIVATE
         ${lwipmdns_SRCS}
        )
    endif()
    if(ADD_MQTT)
        target_compile_definitions(grblHAL PUBLIC MQTT_ENABLE=1)
        target_sources(grblHAL PRIVATE
         ${lwipmqtt_SRCS}
        )
        target_link_libraries(grblHAL PRIVATE
            pico_lwip_mqtt
        )
    endif()
    target_link_libraries(grblHAL PRIVATE
     networking
     webui
    )
endif()

if(ADD_BLUETOOTH)
    target_compile_definitions(grblHAL PUBLIC BLUETOOTH_ENABLE=1)
    target_compile_definitions(grblHAL PUBLIC NDEBUG)
    target_sources(grblHAL PRIVATE
     bt_native.c
    )
    target_include_directories(grblHAL PRIVATE ${PICO_SDK_PATH}/lib/btstack/src)
    target_link_libraries(grblHAL PRIVATE
     pico_btstack_classic
     pico_btstack_ble
     pico_btstack_cyw43
    )
    if(NOT ADD_WIFI)
        target_compile_definitions(grblHAL PUBLIC CYW43_LWIP=0)
        target_link_libraries(grblHAL PRIVATE
         pico_cyw43_arch_poll
        )
    endif()
endif()

if(AddMyPlugin)
    target_sources(grblHAL PRIVATE
     my_plugin.c
    )
endif()

if(ADD_HPGL)
    target_sources(grblHAL PRIVATE
     boards/citoh_cx6000.c
    )
    target_link_libraries(grblHAL PRIVATE
     hpgl
    )
endif()

target_include_directories(grblHAL PRIVATE ${CMAKE_CURRENT_LIST_DIR})
if(PICO_PLATFORM STREQUAL "rp2040" OR PICO_BOARD STREQUAL "pico" OR PICO_BOARD STREQUAL "pico_w")
target_compile_definitions(grblHAL PUBLIC RP_MCU=2040)
target_link_libraries(grblHAL PRIVATE
 hardware_rtc
)
else()
target_compile_definitions(grblHAL PUBLIC RP_MCU=2350)
endif()

target_link_libraries(grblHAL PRIVATE
 grbl
 fatfs
 sdcard
 motors
 trinamic
 spindle
 keypad
 fans
 laser
 bluetooth
 eeprom
 plasma
 misc_plugins
 embroidery
 tinyusb_device_unmarked
 pico_stdlib
 pico_unique_id
 cmsis_core
 hardware_adc
 hardware_dma
 hardware_uart
 hardware_pio
 hardware_i2c
 hardware_spi
 hardware_gpio
 hardware_pwm
 hardware_clocks
 hardware_flash
)

pico_add_extra_outputs(grblHAL)

unset(PICO_BOARD CACHE)
unset(ADD_WIFI CACHE)
unset(ADD_ETHERNET CACHE)
unset(ADD_BLUETOOTH CACHE)
unset(ADD_HPGL CACHE)
unset(ADD_mDNS CACHE)
unset(AddMyPlugin CACHE)
