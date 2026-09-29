#!/usr/bin/env python3
"""Compile the real UC8279 X4 driver with a recording bus and host Arduino shims."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "src"
with tempfile.TemporaryDirectory(prefix="uc8279x4-test-") as directory:
    root = Path(directory)
    for folder in ("driver", "bus", "lut"):
        (root / folder).mkdir()
    for name in ("Uc8279X4Driver.cpp", "Uc8279X4Driver.h", "PanelDriver.h", "X4ProTextAa.h"):
        shutil.copy2(SOURCE / "driver" / name, root / "driver" / name)
    for name in ("Uc8279X3Luts.h", "X4ProTextAaLuts.h", "X4ProImageLuts.h"):
        shutil.copy2(SOURCE / "lut" / name, root / "lut" / name)
    shutil.copy2(SOURCE.parent / "include/GrayscaleCapabilities.h", root / "GrayscaleCapabilities.h")
    panel = root / "driver/PanelDriver.h"
    panel.write_text(panel.read_text().replace("../../include/GrayscaleCapabilities.h", "../GrayscaleCapabilities.h"))
    (root / "Arduino.h").write_text('''#pragma once
#include <cstdint>
#include <cstddef>
#include <cstdio>
#define HIGH 1
#define PROGMEM
#define log_e(...) std::fprintf(stderr, __VA_ARGS__)
inline unsigned long millis() { static unsigned long t; return ++t; }
inline void delay(unsigned long) {}
inline int digitalRead(int) { return 0; }
''')
    shutil.copy2(HERE / "pro_stubs/BoardConfig.h", root / "BoardConfig.h")
    (root / "bus/EpdBus.h").write_text('''#pragma once
#include <cstdint>
#include <cstddef>
#include <vector>
namespace freeink {
enum class BusyPolarity { X3TwoPhase, UcIdleHigh };
class EpdBus {
  uint8_t command=0;
public:
  std::vector<uint8_t> oldPlane, newPlane, lastBank, rawRegisters, lastBwBank;
  unsigned refreshes=0;
  std::vector<std::vector<uint8_t>> banks;
  std::vector<uint8_t> psr;
  void cmd(uint8_t c) { command=c; if(c==0x12) ++refreshes; if(c==0x10) oldPlane.clear(); if(c==0x13) newPlane.clear(); }
  void data(uint8_t v) { if(command==0x00) psr.push_back(v); }
  void data(const uint8_t* p, size_t n) {
    if(command == 0x20 && n == 42) lastBwBank.assign(p,p+n);
    if(n == 49) {
      if(command == 0x20) banks.clear();
      banks.emplace_back(p,p+n);
      if(command == 0x20) rawRegisters.clear();
      rawRegisters.push_back(command);
      if(command == 0x20) lastBank.assign(p,p+n);
    }
  }
  void cmdData(uint8_t c, const uint8_t* p, size_t n) { cmd(c); data(p,n); }
  void sendPlaneFlippedInverted(uint8_t c, const uint8_t* p, uint16_t h, uint16_t wb) {
    auto& dst = c == 0x10 ? oldPlane : newPlane;
    dst.assign(p,p+size_t(h)*wb);
    for(auto& b : dst) b = ~b;
  }
  void sendPlaneFlipped(uint8_t c, const uint8_t* p, uint16_t h, uint16_t wb) {
    (c == 0x10 ? oldPlane : newPlane).assign(p,p+size_t(h)*wb);
  }
  void fillPlane(uint8_t c, uint8_t v, uint16_t h, uint16_t wb) {
    (c == 0x10 ? oldPlane : newPlane).assign(size_t(h)*wb,v);
  }
  void reset(int) {}
  bool isBusy() const { return false; }
  void waitBusy(const char*) {}
  void waitRefreshComplete(const char*) {}
  struct Pins { int8_t busy=0; };
  Pins pins() const { return {}; }
  struct Txn {
    EpdBus& bus;
    void writeBytes(const uint8_t* p, size_t n) { bus.writeBytes(p, n); }
  };
  Txn beginTxn() { return {*this}; }
  void writeBytes(const uint8_t* p, size_t n) {
    if(command==0x10 || command==0x13) {
      auto& dst=command==0x10 ? oldPlane : newPlane; dst.insert(dst.end(),p,p+n);
    }
  }
};
}
''')
    (root / "esp_heap_caps.h").write_text('#pragma once\n#include <cstdlib>\n#define MALLOC_CAP_SPIRAM 1\n#define MALLOC_CAP_8BIT 2\ninline void* heap_caps_malloc(size_t n, int) { return malloc(n); }\n')
    exe = root / "test_uc8279x4"
    for combined in (0, 1):
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra",
                        "-Wno-unused-parameter", f"-DFREEINK_UC8279X4_COMBINED_TEXT={combined}",
                        "-I"+str(root), str(HERE / "test_uc8279x4.cpp"),
                        str(root / "driver/Uc8279X4Driver.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
