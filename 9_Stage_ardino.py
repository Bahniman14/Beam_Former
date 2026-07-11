"""
Solar Zenith Angle & Beamformer Stage Calculator
--------------------------------------------------
Fixed location : Udaipur, Rajasthan (24.58 N, 73.68 E)

You manually type in a date. The script:
  1. Computes the Sun's declination on that date (Skyfield / de421.bsp)
  2. Computes the zenith angle at local solar noon
  3. Maps that to a beamformer Stage (0-9)
  4. Sends the stage number to an Arduino over USB serial, which
     lights up that many LEDs on a 9-LED breadboard indicator.

Requirements:
    pip install skyfield pyserial
    (Skyfield will download de421.bsp the first time it runs, ~17 MB)
"""

from skyfield.api import load
import serial   # pyserial - only needed for the Arduino step
import time
import sys

# -----------------------------------------------------------
# Fixed Observer Location: Udaipur, Rajasthan
# -----------------------------------------------------------
LATITUDE = 24.58    # degrees N
LONGITUDE = 73.68   # degrees E (not needed for the declination/zenith
                     # calc itself, kept here for reference / future use)

# -----------------------------------------------------------
# 1. Get date from user
# -----------------------------------------------------------
def get_date_input():
    print("Enter the date to calculate solar declination for Udaipur")
    year = int(input("Year  (e.g. 2026): "))
    month = int(input("Month (1-12): "))
    day = int(input("Day   (1-31): "))
    return year, month, day


# -----------------------------------------------------------
# 2. Compute solar declination using Skyfield
# -----------------------------------------------------------
def compute_declination(year, month, day):
    ts = load.timescale()
    eph = load('de421.bsp')
    earth = eph['earth']
    sun = eph['sun']

    # Declination changes very slowly within a single day (well under
    # 0.5 degrees), so evaluating at 12:00 UTC is accurate enough for
    # this purpose regardless of Udaipur's actual local solar noon.
    t = ts.utc(year, month, day, 12, 0, 0)

    astrometric = earth.at(t).observe(sun)
    ra, dec, distance = astrometric.radec()
    return dec.degrees


# -----------------------------------------------------------
# 3. Zenith angle at local solar noon
# -----------------------------------------------------------
def compute_zenith_angle(declination):
    return abs(LATITUDE - declination)


# -----------------------------------------------------------
# 4. Map zenith angle -> beamformer stage (0-9)
# -----------------------------------------------------------
def compute_stage(zenith_angle):
    bounds = [
        (0, 3, 0), (3, 8, 1), (8, 13, 2), (13, 18, 3), (18, 23, 4),
        (23, 28, 5), (28, 33, 6), (33, 38, 7), (38, 43, 8), (43, 48, 9),
    ]
    for lo, hi, stage in bounds:
        if stage == 9:
            if lo <= zenith_angle <= hi:
                return stage
        elif lo <= zenith_angle < hi:
            return stage
    return None  # outside 0-48 degree operating range


# -----------------------------------------------------------
# 5. Send stage number to Arduino over serial
# -----------------------------------------------------------
def send_to_arduino(stage, port="COM10", baud=9600):
    try:
        with serial.Serial(port, baud, timeout=2) as ard:
            time.sleep(2)  # Arduino resets when the serial port opens;
                            # give it time to boot before sending data
            ard.write(f"{stage}\n".encode())
            print(f"Sent stage {stage} to Arduino on {port}")

            # Optional: print whatever the Arduino echoes back
            time.sleep(0.5)
            while ard.in_waiting:
                print("Arduino:", ard.readline().decode(errors="ignore").strip())

    except serial.SerialException as e:
        print(f"Could not open {port}: {e}")
        print("Continuing without Arduino communication.")


# ----
# -------------------------------------------------------
# Main
# -----------------------------------------------------------
if __name__ == "__main__":
    year, month, day = get_date_input()
    declination = compute_declination(year, month, day)
    zenith_angle = compute_zenith_angle(declination)
    stage = compute_stage(zenith_angle)

    print(f"\nDate               : {year}-{month:02d}-{day:02d}")
    print(f"Solar Declination  : {declination:.4f}°")
    print(f"Zenith Angle       : {zenith_angle:.2f}°")

    if stage is None:
        print("Zenith angle is outside the beamformer operating range (0-9)!")
        sys.exit(1)

    print(f"Selected Stage     : {stage}  ->  {stage} LED(s) will light up")

    # IMPORTANT: change "COM3" to your Arduino's actual port.
    # Windows   : check Arduino IDE > Tools > Port (e.g. COM3, COM5)
    # Mac/Linux : usually /dev/tty.usbserial-xxxx or /dev/ttyACM0
    send_to_arduino(stage, port="COM10")