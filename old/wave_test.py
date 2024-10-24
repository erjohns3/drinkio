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

pin = 17
enable = 22

pi.set_mode(pin, pigpio.OUTPUT)
pi.set_mode(enable, pigpio.OUTPUT)

pi.write(enable, 0)

pi.wave_clear()

waveforms = []

for i in range(10):
    # freq = 400 + i*20
    freq = 600
    delay = round(500000 / freq)
    steps = round(1000000 / (2 * delay))
    print(f'steps: {steps}, delay: {delay}')
    pulses = []
    for step in range(steps):
        pulses.append(pigpio.pulse(0, 1<<pin, delay))
        pulses.append(pigpio.pulse(1<<pin, 0, delay))
    waveforms.append(pulses)
    # pi.wave_clear()
    # pi.wave_add_generic(pulses)

    # print(f'seconds: {pi.wave_get_micros()/1000000} / {pi.wave_get_max_micros()/1000000}')
    # print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')
    # print(f'cbs: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')

    # waveforms.append(pi.wave_create())
    

start_time = time.time()

wids = []
times = [0]

for i in range(len(waveforms)):
    # start = time.time()
    print(f'wave: {pi.wave_tx_at()}')
    if len(wids) >= 2:
        pi.wave_delete(wids[-2])
        while pi.wave_tx_at() == 0:
            time.sleep(0.03)
    pi.wave_add_generic(waveforms[i])
    times.append(pi.wave_get_micros()/1000000)
    wids.append(pi.wave_create())
    print(f'id: {wids[-1]}, time: {times[-1]}')
    cbs = pi.wave_send_using_mode(wids[-1], pigpio.WAVE_MODE_ONE_SHOT_SYNC)
    
    # time.sleep((times[-1] / 2) + (times[-2] / 2))


# print(waves)

# pi.wave_chain([
#    waves[0], waves[1], waves[2], waves[3], waves[4]
# ])

while pi.wave_tx_busy():
    time.sleep(0.05)

print(time.time() - start_time)