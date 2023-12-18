import threading
import pigpio
import time
import sys
import json
import signal
import pathlib

pi = pigpio.pi()

pi.wave_clear()

def stop():
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

motor_enable_pins = [22, 5, 23]
motor_dir_pins = [27, 6, 24]
motor_pul_pins = [17, 13, 25]

motor = int(sys.argv[1])
steps = int(sys.argv[2])
freq = int(sys.argv[3])

print(f'motor: {motor}, steps: {steps}')

if steps == 0:
    pi.write(motor_enable_pins[motor], 1)
    exit()

if steps >= 0:
    pi.write(motor_dir_pins[motor], 0)
else:
    pi.write(motor_dir_pins[motor], 1)
    steps = -steps

pi.set_mode(motor_pul_pins[motor], pigpio.OUTPUT)

pi.write(motor_enable_pins[motor], 0)
time.sleep(0.25)

pulses = []

# freq = tick / sec

# freq_low = 500
# freq_high = 500
# freq_accel = 10

# steps_accel = min((freq_high - freq_low) / freq_accel, steps / 2)

# freq = freq_low
# for i in range(steps):
#     len = round(1000000 / freq / 2)
#     pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], len))
#     pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, len))
#     if i < steps_accel:
#         freq = min(freq + freq_accel, freq_high)
#     elif i > steps - steps_accel:
#         freq = max(freq - freq_accel, freq_low)

# pi.wave_add_generic(pulses)

for i in range(steps):
    len = round(1000000 / freq / 2)
    pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], len))
    pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, len))

pi.wave_add_generic(pulses)
stepper_wave = pi.wave_create()
pi.wave_send_once(stepper_wave)

# pi.wave_chain([
#     255, 0, 
#     stepper_pulse,
#     255, 1, steps & 255, steps >> 8
# ])

while pi.wave_tx_busy():
    time.sleep(0.1)

time.sleep(0.25)

stop()

exit()
