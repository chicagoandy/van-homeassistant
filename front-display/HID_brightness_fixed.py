#!/usr/bin/env python3
"""Set Waveshare 11.9" USB HID display brightness, then give the
interface back to the touch driver so the touchscreen keeps working.

Usage: sudo python3 HID_brightness_fixed.py <0-100>
"""
import sys
import usb.core
import usb.util

VID, PID, INTF = 0x0712, 0x000A, 0
COMMAND_PREFIX = [0x09, 0x08, 0xF7]


def to_raw(percent):
    percent = max(0, min(100, int(percent)))
    return int(percent / 100 * 255)


def send(ep, level):
    level = max(0, min(255, int(level)))
    ep.write(COMMAND_PREFIX + [level, (~level) & 0xFF])


def main():
    if len(sys.argv) != 2:
        print("Usage: sudo python3 HID_brightness_fixed.py <0-100>")
        sys.exit(1)
    try:
        percent = max(0, min(100, int(sys.argv[1])))
    except ValueError:
        print("Error: brightness must be a number from 0 to 100.")
        sys.exit(1)

    dev = usb.core.find(idVendor=VID, idProduct=PID)
    if dev is None:
        print("Error: display not found (check lsusb).")
        sys.exit(1)

    detached = False
    try:
        if dev.is_kernel_driver_active(INTF):
            dev.detach_kernel_driver(INTF)
            detached = True

        # Only set the configuration if the device has none; re-setting it
        # resets the device and is what upsets the touch controller.
        try:
            cfg = dev.get_active_configuration()
        except usb.core.USBError:
            dev.set_configuration()
            cfg = dev.get_active_configuration()

        usb.util.claim_interface(dev, INTF)
        ep = usb.util.find_descriptor(
            cfg[(INTF, 0)],
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress)
            == usb.util.ENDPOINT_OUT,
        )
        if ep is None:
            print("Error: USB OUT endpoint not found.")
            sys.exit(1)

        level = to_raw(percent)
        send(ep, 0)        # Waveshare's sequence: 0, then the level twice
        send(ep, level)
        send(ep, level)
        print(f"brightness = {percent}%")
    except usb.core.USBError as exc:
        print(f"USB error: {exc} (run with sudo)")
        sys.exit(1)
    finally:
        try:
            usb.util.release_interface(dev, INTF)
        except Exception:
            pass
        if detached:
            try:
                dev.attach_kernel_driver(INTF)   # touch works again
            except Exception as exc:
                print(f"Warning: could not reattach touch driver: {exc}")
        usb.util.dispose_resources(dev)


if __name__ == "__main__":
    main()
