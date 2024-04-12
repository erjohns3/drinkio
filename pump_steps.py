import math


ROLLER_STEPS = 200 / 3
roll_lut = [
    (0.000,	0.0),
    (0.046,	3.3),
    (0.106,	6.7),
    (0.152,	10.0),
    (0.185,	13.3),
    (0.199,	16.7),
    (0.212,	20.0),
    (0.212,	23.3),
    (0.212,	26.7),
    (0.258,	30.0),
    (0.311,	33.3),
    (0.364,	36.7),
    (0.437,	40.0),
    (0.497,	43.3),
    (0.563,	46.7),
    (0.636,	50.0),
    (0.722,	53.3),
    (0.781,	56.7),
    (0.861,	60.0),
    (0.947,	63.3),
    (1.000,	66.7),
]

WATER_DENSITY = 1
WATER_CARBON = 0
# (100000-2600)*((101.49-51.11)/(6000-2600))+51.11
water_lut = [
    (0.00, 0),
    (4.14, 200),
    (8.05, 400),
    (12.09, 600),
    (16.58, 800),
    (21.43, 1000),
    (25.91, 1200),
    (30.21, 1400),
    (34.32, 1600),
    (38.58, 1800),
    (42.13, 2000),
    (45.30, 2200),
    (48.12, 2400),
    (51.11, 2600),
    (1494.35, 100000),
]

SYRUP_DENSITY = 1.1484
# (100000-2600)*((91.50-49.15)/(6000-2600))+49.15
syrup_lut = [
    (0.00, 0),
    (3.93, 200),
    (7.72, 400),
    (11.42, 600),
    (16.02, 800),
    (20.68, 1000),
    (25.04, 1200),
    (29.35, 1400),
    (33.47, 1600),
    (37.77, 1800),
    (41.10, 2000),
    (44.28, 2200),
    (46.60, 2400),
    (49.15, 2600),
    (1262.35, 100000),
]

SELTZER_CARBON = 1
seltzer_lut = [
    (0.0, 0),
    (6.2, 400),
    (12.8, 800),
    (14.8, 1000),
    (21.0, 2000),
    (28.2, 3000),
    (32.5, 4000),
    (39.0, 5000),
    (44.7, 6000),
    (745, 100000),
]


def get_lut_steps(volume, lut):
    for i in range(1, len(lut)):
        if lut[i][0] > volume:
            volume_high = lut[i][0]
            volume_low = lut[i-1][0]
            step_high = lut[i][1]
            step_low = lut[i-1][1]
            step_rate = (step_high - step_low) / (volume_high - volume_low)
            steps = (volume - volume_low) * step_rate + step_low
            full_steps = steps // ROLLER_STEPS * ROLLER_STEPS
            roll_volume = (steps % ROLLER_STEPS) / ROLLER_STEPS
            mid_steps = get_roll_steps(roll_volume)
            return full_steps + mid_steps


def get_roll_steps(volume):
    for i in range(1, len(roll_lut)):
        if roll_lut[i][0] > volume:
            volume_high = roll_lut[i][0]
            volume_low = roll_lut[i-1][0]
            step_high = roll_lut[i][1]
            step_low = roll_lut[i-1][1]
            step_rate = (step_high - step_low) / (volume_high - volume_low)
            steps = (volume - volume_low) * step_rate + step_low
            return steps
        

def get_attribute_mult(attribute, step_offset, step_base, attribute_offset, attribute_base):
    step_rate = (step_offset - step_base) / (attribute_offset - attribute_base)
    steps = (attribute - attribute_base) * step_rate + step_base
    return steps / step_base

fluid_density = [1, 1.3]

volume = 100
density = 1.3
carbon = 0

step_water = get_lut_steps(volume, water_lut)
step_syrup = get_lut_steps(volume, syrup_lut)
step_seltzer = get_lut_steps(volume, seltzer_lut)

carbon_mult = get_attribute_mult(carbon, step_seltzer, step_water, SELTZER_CARBON, WATER_CARBON)
density_mult = get_attribute_mult(density, step_syrup, step_water, SYRUP_DENSITY, WATER_DENSITY)

steps = step_water * carbon_mult * density_mult

print(density_mult)
