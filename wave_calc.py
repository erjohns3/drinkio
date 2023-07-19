
import sys

PUMP_RATE = 0.0010149108485
TUBE_VOLUME = 0.581

volume = flow_pulse = float(sys.argv[1])

pump_rises = round((volume + 0.773) / 0.000854)
print(pump_rises)