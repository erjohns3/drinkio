import math
import pigpio
import time
import sys
import json
from os import path

import pathlib
import asyncio
import board
import adafruit_mprls

pi = pigpio.pi()

i2c = board.I2C()
mpr = adafruit_mprls.MPRLS(i2c, psi_min=0, psi_max=25)

PUMP_ENABLE_PIN = 23
PUMP_DIR_PIN = 24
PUMP_PULSE_PIN = 25

PUMP_MICRO_STEP = 16
PUMP_PRIME_VOLUME = 50
PUMP_MAX_VOLUME = 250
PUMP_TIP_CLEAR = 400

file = 'calibration_data.json'
directory = str(pathlib.Path(__file__).parent.absolute())

with open(path.join(directory, file), 'r') as f:
    calibration_data = json.loads(f.read())

pi.set_mode(PUMP_ENABLE_PIN, pigpio.OUTPUT)
pi.set_mode(PUMP_DIR_PIN, pigpio.OUTPUT)
pi.set_mode(PUMP_PULSE_PIN, pigpio.OUTPUT)

pump_offset = 0

ROLLER_STEPS = 200 / 3
roll_lut = [
    [0.00, 0],
    [0.04, 3],
    [0.08, 6],
    [0.15, 9],
    [0.26, 12],
    [0.31, 15],
    [0.31, 18],
    [0.32, 21],
    [0.32, 24],
    [0.32, 27],
    [0.32, 30],
    [0.32, 33],
    [0.35, 36],
    [0.36, 39],
    [0.41, 42],
    [0.46, 45],
    [0.52, 48],
    [0.59, 51],
    [0.65, 54],
    [0.72, 57],
    [0.83, 60],
    [0.89, 63],
    [0.98, 66],
]

density_lut = []
carbonation_lut = []
for key in calibration_data:
    data = calibration_data[key]
    # data['volume'] = []
    for mass in data['mass']:
        data['volume'].append([mass[0] / data['density'], mass[1]])
    density_lut.append([data['density'], key])
    carbonation_lut.append([data['carbonation'], key])
density_lut.sort(key=lambda x: x[0])
carbonation_lut.sort(key=lambda x: x[0])


def remap(old_val, old_low, old_high, new_low, new_high):
    return (old_val - old_low) * (new_high - new_low) / (old_high - old_low) + new_low


def get_volume_lut(volume, lut):
    for i in range(1, len(lut)):
        if lut[i][0] > volume:
            break
    return remap(volume, lut[i-1][0], lut[i][0], lut[i-1][1], lut[i][1])


def get_roller_steps(volume, lut):
    steps = get_volume_lut(volume, lut)
    full_steps = steps // ROLLER_STEPS * ROLLER_STEPS
    roll_volume = (steps % ROLLER_STEPS) / ROLLER_STEPS
    mid_steps = get_volume_lut(roll_volume, roll_lut)
    return full_steps + mid_steps


def get_attribute_lut(volume, attribute, lut):
    for i in range(1, len(lut)):
        if lut[i][0] > attribute:
            break
    return remap(attribute, lut[i-1][0], lut[i][0], get_roller_steps(volume, calibration_data[lut[i-1][1]]['volume']), get_roller_steps(volume, calibration_data[lut[i][1]]['volume']))


def get_pump_steps(volume, density, carbonation):
    steps_water = get_roller_steps(volume, calibration_data['water']['volume'])
    mult_density = get_attribute_lut(volume, density, density_lut) / steps_water
    # mult_carbonation = get_attribute_lut(volume, carbonation, carbonation_lut) / steps_water
    return round(steps_water * mult_density)


def get_ml(oz):
    return oz * 29.5735


async def pump_wash(count):
    for i in range(count):
        clean_steps = get_pump_steps(PUMP_MAX_VOLUME, 1, 0)
        await pump(clean_steps, zero=True)


async def pump(steps, frequency=1000, zero=False):
    global pump_offset

    if zero:
        steps = round(steps - ((steps + pump_offset) % (math.copysign(200, steps)*-1)))

    step_group = math.ceil(abs(steps) / 65000)
    step_rounds = round(steps / step_group)
    steps = step_rounds * step_group

    pump_offset = (steps + pump_offset) % 200
    print(f'    PUMP steps: {steps}, offset: {pump_offset}')

    pi.wave_clear()

    await pump_enable()

    pulses = []

    if steps >= 0:
        pulses.append(pigpio.pulse(1<<PUMP_DIR_PIN, 0, 1000))
    else:
        pulses.append(pigpio.pulse(0, 1<<PUMP_DIR_PIN, 1000))

    pi.wave_add_generic(pulses)
    setup_wave = pi.wave_create()

    pulses = []

    step_period = round(1000000/(frequency*PUMP_MICRO_STEP)/2)

    for i in range(PUMP_MICRO_STEP * step_group):
        pulses.append(pigpio.pulse(0, 1<<PUMP_PULSE_PIN, step_period))
        pulses.append(pigpio.pulse(1<<PUMP_PULSE_PIN, 0, step_period))
    pi.wave_add_generic(pulses)

    full_step_wave = pi.wave_create()

    # pi.wave_add_generic([
    #     pulses.append(pigpio.pulse(0, 1<<PUMP_PULSE_PIN, step_period)),
    #     pulses.append(pigpio.pulse(1<<PUMP_PULSE_PIN, 0, step_period))
    # ])
    # micro_step_wave = pi.wave_create()

    pi.wave_chain([
        setup_wave,
        255, 0,
        full_step_wave,
        255, 1, abs(step_rounds) & 255, abs(step_rounds) >> 8
    ])

    pressure_list = [1010] * 7
    pressure_total = 1010 * 7
    pressure_index = 0
    pressure_avg = pressure_total / len(pressure_list)
    time_total = round(abs(steps) / frequency)
    start_time = time.time()
    time_elapsed = 0


    while pi.wave_tx_busy():
        try:
            pressure_curr = mpr.pressure
        except:
            pressure_curr = 0
            # print('pressure read error')

        pressure_total -= pressure_list[pressure_index % len(pressure_list)]
        pressure_list[pressure_index % len(pressure_list)] = pressure_curr
        pressure_total += pressure_curr
        pressure_index += 1
        pressure_avg = pressure_total / len(pressure_list)
        # print(f'pressure - curr: {round(pressure_curr)}, avg: {round(pressure_avg)}')
        if __name__ == "__main__":
            if time.time() - start_time > time_elapsed:
                print(f'    PUMP time remaining: {time_total - time_elapsed}')
                time_elapsed += 1
        await asyncio.sleep(0.02)
    print(f'    PUMP pressure: {round(pressure_avg)}')
    return pressure_avg


async def pump_enable():
    if pi.read(PUMP_ENABLE_PIN):
        pi.write(PUMP_PULSE_PIN, 1)
        pi.write(PUMP_ENABLE_PIN, 0)
        await asyncio.sleep(0.5)


def pump_disable():
    pi.write(PUMP_ENABLE_PIN, 1)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--steps', type=int)
    parser.add_argument('--volume', type=float)
    parser.add_argument('--density', type=float, default=1)
    parser.add_argument('--carbonation', type=float, default=0)
    parser.add_argument('--frequency', type=float, default=1000)
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        pump_disable()
        pi.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)


    async def start_async():
        if args.volume:
            steps = get_pump_steps(args.volume, args.density, args.carbonation)
            await pump(steps)
        elif args.steps:
            steps = args.steps
            if steps == 0:
                pump_disable()
                return
            await pump(steps, frequency=args.frequency)

    asyncio.run(start_async())
