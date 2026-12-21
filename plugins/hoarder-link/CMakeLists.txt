cmake_minimum_required(VERSION 3.22)

project(HoarderLink VERSION 0.1.0)

if(POLICY CMP0135)
  cmake_policy(SET CMP0135 NEW)
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(APPLE)
  set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "Minimum macOS deployment version")
endif()

option(HOARDER_LINK_COPY_AFTER_BUILD "Copy built plugins into user Plug-Ins folders after build" ON)

include(FetchContent)
FetchContent_Declare(
  JUCE
  URL https://github.com/juce-framework/JUCE/archive/refs/tags/9.0.5.tar.gz
  DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
FetchContent_MakeAvailable(JUCE)

if(WIN32)
  set(HOARDER_LINK_FORMATS VST3)
  set(HOARDER_VST3_DIR "$ENV{LOCALAPPDATA}/Programs/Common/VST3")
  set(HOARDER_AU_DIR "")
elseif(APPLE)
  set(HOARDER_LINK_FORMATS VST3 AU)
  set(HOARDER_VST3_DIR "$ENV{HOME}/Library/Audio/Plug-Ins/VST3")
  set(HOARDER_AU_DIR "$ENV{HOME}/Library/Audio/Plug-Ins/Components")
else()
  set(HOARDER_LINK_FORMATS VST3)
  set(HOARDER_VST3_DIR "$ENV{HOME}/.vst3")
  set(HOARDER_AU_DIR "")
endif()

if(HOARDER_LINK_COPY_AFTER_BUILD)
  set(_HOARDER_COPY_AFTER_BUILD TRUE)
  file(MAKE_DIRECTORY "${HOARDER_VST3_DIR}")
  if(HOARDER_AU_DIR)
    file(MAKE_DIRECTORY "${HOARDER_AU_DIR}")
  endif()
else()
  set(_HOARDER_COPY_AFTER_BUILD FALSE)
endif()

set(_HOARDER_PLUGIN_ARGS
  COMPANY_NAME "Hoarder"
  BUNDLE_ID com.hoarder.link
  IS_SYNTH TRUE
  NEEDS_MIDI_INPUT TRUE
  NEEDS_MIDI_OUTPUT FALSE
  IS_MIDI_EFFECT FALSE
  EDITOR_WANTS_KEYBOARD_FOCUS FALSE
  COPY_PLUGIN_AFTER_BUILD ${_HOARDER_COPY_AFTER_BUILD}
  VST3_COPY_DIR "${HOARDER_VST3_DIR}"
  PLUGIN_MANUFACTURER_CODE Hord
  PLUGIN_CODE Hlnk
  FORMATS ${HOARDER_LINK_FORMATS}
  PRODUCT_NAME "Hoarder Link"
  NEEDS_WEB_BROWSER FALSE
  NEEDS_CURL FALSE)

if(HOARDER_AU_DIR)
  list(APPEND _HOARDER_PLUGIN_ARGS AU_COPY_DIR "${HOARDER_AU_DIR}")
endif()

juce_add_plugin(HoarderLink ${_HOARDER_PLUGIN_ARGS})

target_sources(HoarderLink
  PRIVATE
    src/LinkClient.cpp
    src/LinkClient.h
    src/PreviewPlayer.cpp
    src/PreviewPlayer.h
    src/PluginEditor.cpp
    src/PluginEditor.h
    src/PluginProcessor.cpp
    src/PluginProcessor.h)

target_compile_definitions(HoarderLink
  PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0)

target_link_libraries(HoarderLink
  PRIVATE
    juce::juce_audio_utils
  PUBLIC
    juce::juce_recommended_config_flags
    juce::juce_recommended_warning_flags)
