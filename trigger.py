import math
import time
import argparse
import signal
import sys

import pigpio


def stop():
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

pi = pigpio.pi()

pin = 21

pi.set_mode(pin, pigpio.OUTPUT)

start = pi.get_current_tick()
end = pi.get_current_tick()
print(pigpio.tickDiff(start, end))

start = time.perf_counter()

pi.gpio_trigger(pin, 100, 1)
pi.gpio_trigger(pin, 100, 1)

end = time.perf_counter()

print((end - start)*1000000)