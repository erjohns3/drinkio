import threading
import pigpio
import time
import sys
import json
import signal
import pathlib

pi = pigpio.pi()

def stop():
    pi.write(ENABLE_PIN, 1)
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

TILT_UP = 400000
TILT_DOWN = 485000
TILT_DOWN_SPEED = 50000 # pwm change per second
TILT_UP_SPEED = 50000 # pwm change per second
TILT_PERIOD = 0.01

TILT_PIN = 13

FLOW_PIN = 17
ENABLE_PIN = 22
PUMP_PIN = 27

tilt_curr = TILT_UP

PUMP_FREQ = 320

flow_pulse = int(sys.argv[1])

print(f'flow pulse: {flow_pulse}')

flow_ticks = 0
cycle = 0

def flow(pin, level, tick):
    global flow_ticks
    if level < 2:
        flow_ticks += 1
        print(flow_ticks)

# flow_time = (drink[ingredient] + 0.581) / 0.256
# flow_pulse = int(flow_time * PUMP_FREQ)
# flow_time = (volume + 0.581) / 0.256
# print("pump time: {} - {}".format(volume, flow_time), flush=True)

pi.set_mode(ENABLE_PIN, pigpio.OUTPUT)
pi.write(ENABLE_PIN, 0)

pi.set_mode(FLOW_PIN, pigpio.INPUT)
pi.set_pull_up_down(FLOW_PIN, pigpio.PUD_OFF)
pi.callback(FLOW_PIN, pigpio.RISING_EDGE, flow)

# pulse_len = round(1000000/PUMP_FREQ/2)
# pi.wave_add_generic([
#     pigpio.pulse(1<<PUMP_PIN, 0, pulse_len),
#     pigpio.pulse(0, 1<<PUMP_PIN, pulse_len)
# ])
# pump_pulse = pi.wave_create()

while True:
    print("tilt down", flush=True)
    while tilt_curr != TILT_DOWN:
        tilt_curr = min(tilt_curr + (TILT_DOWN_SPEED * TILT_PERIOD), TILT_DOWN)
        pi.hardware_PWM(TILT_PIN, 333, int(tilt_curr))
        time.sleep(TILT_PERIOD)

    time.sleep(3)

    # pi.wave_chain([
    #     255, 0, 
    #     pump_pulse,
    #     255, 1, flow_pulse & 255, flow_pulse >> 8
    # ])

    # while pi.wave_tx_busy():
    #     time.sleep(0.05)

    # pi.wave_tx_stop()
    # time.sleep(2)

    while tilt_curr != TILT_UP:
        tilt_curr = max(tilt_curr - (TILT_UP_SPEED * TILT_PERIOD), TILT_UP)
        pi.hardware_PWM(TILT_PIN, 333, int(tilt_curr))
        time.sleep(TILT_PERIOD)

    print("tilt up done", flush=True)

    # time.sleep(2)
    # pi.wave_chain([
    #     255, 0, 
    #     pump_pulse,
    #     255, 3
    # ])

    time.sleep(3)

    cycle += 1

    print(f'cycles: {cycle}')

pi.write(ENABLE_PIN, 1)

stop()

exit()

1 / 1