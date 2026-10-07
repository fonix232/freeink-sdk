// Boards with a usbDetect pin but no charger IC can still report external power:
// the pin is the input rail's presence signal, read with the pull that puts a
// disconnected line in the absent state. The PaperS3's USB_DET is an analog
// divider instead, so it must not be configured or read as a digital pin here.

#include <Arduino.h>  // the host stub (hostDigitalPin)
#include <cstddef>
#include <cstdio>
#include <initializer_list>
#include <vector>  // BoardConfig.h range-for over a pin list

#include <BatteryMonitor.h>
#include <BoardConfig.h>

// The stub I2C bus has nothing on it: the charger/gauge path answers "not
// observed", which is exactly the PaperS3 situation, so the code must fall
// through to the detect pin.
bool hostI2cRead(uint8_t, uint8_t, uint8_t*, size_t) { return false; }
bool hostI2cWrite(uint8_t, const std::vector<uint8_t>&) { return false; }

namespace {

int failures = 0;

void check(bool ok, const char* what) {
  std::printf("  %s  %s\n", ok ? "ok  " : "FAIL", what);
  if (!ok) ++failures;
}

}  // namespace

int main() {
  // PaperS3: USB_DET is analog (board support), so no digital detect pin.
  BoardConfig::ACTIVE = BoardConfig::M5PAPER_S3;
  BatteryMonitor monitor;
  bool known = true;
  hostPinModeCalls = 0;
  hostDigitalReadCalls = 0;
  check(BoardConfig::M5PAPER_S3.usbDetect == BoardConfig::PIN_UNASSIGNED, "PaperS3: no digital USB-detect pin");
  check(!monitor.isExternalPowerPresent(&known) && !known, "PaperS3: no external-power observation");
  check(hostPinModeCalls == 0 && hostDigitalReadCalls == 0, "PaperS3: USB check leaves the divider unloaded");

  // A board with a digital detect pin, in both polarities.
  BoardConfig::ACTIVE.usbDetect = 5;
  BoardConfig::ACTIVE.usbDetectActiveHigh = false;
  hostDigitalPin = LOW;
  check(monitor.isExternalPowerPresent(&known) && known, "active-low board: LOW -> present");
  hostDigitalPin = HIGH;
  check(!monitor.isExternalPowerPresent(&known), "active-low board: HIGH -> absent");
  BoardConfig::ACTIVE.usbDetectActiveHigh = true;
  hostDigitalPin = HIGH;
  check(monitor.isExternalPowerPresent(&known), "active-high board: HIGH -> present");
  hostDigitalPin = LOW;
  check(!monitor.isExternalPowerPresent(&known), "active-high board: LOW -> absent");

  // A board with no detect pin keeps answering "no opinion".
  BoardConfig::ACTIVE.usbDetect = BatteryMonitor::PIN_NONE;
  known = true;
  check(!monitor.isExternalPowerPresent(&known), "no detect pin -> false");
  check(!known, "no detect pin -> unknown");

  // Both X3 panels share SDA20/SCL0. SDA must never become a USB input.
  for (const auto& profile : {BoardConfig::XTEINK_X3, BoardConfig::XTEINK_X3_UC8279}) {
    BoardConfig::ACTIVE = profile;
    BatteryMonitor x3Monitor;
    std::printf("  profile: %s\n", profile.name);
    check(profile.usbDetect == BoardConfig::PIN_UNASSIGNED, "X3: no dedicated USB-detect pin");
    check(profile.batteryGauge.i2cSda == 20 && profile.batteryGauge.i2cScl == 0, "X3: gauge keeps SDA20/SCL0");
    for (int level : {LOW, HIGH}) {
      hostDigitalPin = level;
      hostPinModeCalls = 0;
      hostDigitalReadCalls = 0;
      known = true;
      check(!x3Monitor.isExternalPowerPresent(&known), "X3: no external-power observation");
      check(!known, "X3: caller must fall back to gauge charging status");
      check(hostPinModeCalls == 0, "X3: USB check does not configure GPIO");
      check(hostDigitalReadCalls == 0, "X3: USB check does not read GPIO");
    }
  }

  std::printf(failures == 0 ? "all usb-detect checks passed\n" : "%d check(s) FAILED\n", failures);
  return failures == 0 ? 0 : 1;
}
