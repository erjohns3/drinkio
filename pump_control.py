import math
import threading
import pigpio
import time
import sys
import json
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

WATER_DENSITY = 1
WATER_CARBON = 0
water_lut = [
    [0.00, 0],
    [3.62, 200],
    [7.76, 400],
    [11.76, 600],
    [16.22, 800],
    [20.46, 1000],
    [24.86, 1200],
    [28.00, 1400],
    [31.96, 1600],
    [34.58, 1800],
    [37.37, 2000],
    [40.03, 2200],
    [42.38, 2400],
    [45.85, 2600],
    [48.87, 2800],
    [52.23, 3000],
    [54.79, 3200],
    [58.58, 3400],
    [61.45, 3600],
    [64.48, 3800],
    [66.97, 4000],
    [99.47, 6000],
]

density_lut = [
    [0.927, [
        [0.00, 0],
        [3.47, 200],
        [11.27, 600],
        [19.63, 1000],
        [26.81, 1400],
        [29.22, 1600],
        [34.41, 2000],
        [40.00, 2600],
        [45.30, 3000],
        [52.23, 3600],
        [57.18, 4000],
        [82.26, 6000],
    ]],
    [1.142, [
        [0.00, 0],
        [4.42, 200],
        [12.93, 600],
        [27.52, 1200],
        [37.35, 1800],
        [43.68, 2400],
        [49.60, 3000],
        [57.60, 3600],
        [66.20, 4200],
        [122.04, 8400],
    ]],
    [1.275, [
        [0.00, 0],
        [4.79, 200],
        [13.58, 600],
        [28.54, 1200],
        [37.58, 1800],
        [42.87, 2400],
        [45.28, 3000],
        [47.22, 4200],
        [52.22, 6000],
        [62.08, 7800],
        [75.69, 9600],
        [84.00, 11400],
    ]],
]

carbon_lut = [
    [1, [
        [0.00, 0],
        [22.00, 1200],
        [33.00, 2400],
        [39.00, 3000],
        [44.00, 4200],
        [56.00, 6000],
        [65.00, 7200],
        [87.00, 12000],
    ]],
]


for i in range(len(density_lut)):
    for j in range(len(density_lut[i][1])):
        density_lut[i][1][j][0] /= density_lut[i][0]

index = len(density_lut)
for i in range(len(density_lut)):
    if density_lut[i][0] > WATER_DENSITY:
        index = i
        break
density_lut.insert(index, (WATER_DENSITY, water_lut))

index = len(carbon_lut)
for i in range(len(carbon_lut)):
    if carbon_lut[i][0] > WATER_CARBON:
        index = i
        break
carbon_lut.insert(index, (WATER_CARBON, water_lut))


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
    return remap(attribute, lut[i-1][0], lut[i][0], get_roller_steps(volume, lut[i-1][1]), get_roller_steps(volume, lut[i][1]))


def get_pump_steps(volume, density, carbon):
    steps_water = get_roller_steps(volume, water_lut)
    mult_density = get_attribute_lut(volume, density, density_lut) / steps_water
    mult_carbon = get_attribute_lut(volume, carbon, carbon_lut) / steps_water
    return round(steps_water * mult_density * mult_carbon)


def get_ml(oz):
    return oz * 29.5735


async def pump(steps, frequency=1000, zero=False):
    global pump_offset

    if zero:
        steps = round(steps - ((steps + pump_offset) % (math.copysign(200, steps)*-1)))

    step_group = math.ceil(abs(steps) / 65000)
    step_rounds = round(steps / step_group)
    steps = step_rounds * step_group

    pump_offset = (steps + pump_offset) % 200
    print(f'pump steps: {steps}, offset: {pump_offset}')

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
        if time.time() - start_time > time_elapsed:
            print(f'pump time remaining: {time_total - time_elapsed}')
            time_elapsed += 1
        await asyncio.sleep(0.02)
    print(f'pump pressure: {round(pressure_avg)}')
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
    parser.add_argument('--steps', nargs="*")
    parser.add_argument('--volume', nargs="*")
    parser.add_argument('--frequency', nargs="*")
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        pump_disable()
        pi.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)


    async def start_async():
        if args.volume:
            volume = float(args.volume[0])
            density = 1
            carbon = 0
            steps = get_pump_steps(volume, density, carbon)
            print(steps)
            # await pump(steps)
        elif args.steps:
            steps = int(args.steps[0])
            if steps == 0:
                pump_disable()
                return
            if args.frequency:
                frequency = float(args.frequency[0])
            else:
                frequency = 1000
            await pump(steps, frequency=frequency)


    asyncio.run(start_async())
