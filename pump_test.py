import math

# length: cm: centimeter
# area: cm^2: square centimeter
# volume: cm^3: cubic centimeter, ml: milliliter
# mass: g: gram
# force: g*cm/s^2: dyne
# pressure: g/cm*s^2

pressure_ambient = 1033.23

fluid_density = [1, 1.3]

# volume(ml), height(cm)
height_lut = [
    (0,  0),
    (12.5, 61),
    (14, 66),
    (16, 51),
    (18, 66),
    (20, 51),
    (24, 51),
    (26, 48),
    (31, 48),
    (33, 61),
    (35, 48),
    (38, 5),
    (45, 18)
]

pump_lut = [
    (0.00, 0.000),
    (0.05, 0.046),
    (0.10, 0.106),
    (0.15, 0.152),
    (0.20, 0.185),
    (0.25, 0.199),
    (0.30, 0.212),
    (0.35, 0.212),
    (0.40, 0.212),
    (0.45, 0.258),
    (0.50, 0.311),
    (0.55, 0.364),
    (0.60, 0.437),
    (0.65, 0.497),
    (0.70, 0.563),
    (0.75, 0.636),
    (0.80, 0.722),
    (0.85, 0.781),
    (0.90, 0.861),
    (0.95, 0.947),
    (1.00, 1.000),
]

step_table = []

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

carbon_lut = [
    (0.0, 0),
    (6.2, 400),
    (12.8, 800),
    (14.8, 1000),
    (21.0, 2000),
    (28.2, 3000),
    (32.5, 4000),
    (39.0, 5000),
    (44.7, 6000),
]



volume_pump = 40

def get_height(volume):
    for i in range(1, len(height_lut)):
        if height_lut[i][0] > volume:
            volume_next = height_lut[i][0]
            volume_prev = height_lut[i-1][0]
            height_next = height_lut[i][1]
            height_prev = height_lut[i-1][1]
            ratio = (volume - volume_prev) / (volume_next - volume_prev)
            return (height_next - height_prev) * ratio + height_prev


def get_volume(drink, volume):
    volume_desired = min(volume, volume_pump)
    pressure_height = fluid_density[drink] * get_height(volume_desired)
    volume_extra = volume_pump * pressure_height / pressure_ambient
    volume_total = volume + volume_extra

    pressure_init = (1 - (volume_desired / volume_pump)) * pressure_ambient 
    pressure_init = 0
    pressure_height = fluid_density[drink] * get_height(volume_desired)
    pressure_2 = pressure_init + pressure_height
    pressure_2 = 61

    volume_actual = (volume_pump * pressure_height / pressure_ambient) - volume_desired 



P + dgy = P + dgy
1033 + 0 = 972 + 61




def get_pressure(fluid_volume, density):
    if fluid_volume <= straw_volume:
        volume = fluid_volume
    else:
        volume = straw_volume
    fluid_volume -= volume
    height = volume / straw_area
    pressure = 
    pressure_ratio = 
    air_volume = 
    pump_volume = (height * density * 9.81 / ambient_pressure * (prime_volume - volume)) + volume

    if fluid_volume <= 0:
        return pump_volume
    
    if fluid_volume <= tube_volume:
        volume = fluid_volume
    else:
        volume = tube_volume


    if fluid_volume <= 


# def get_pressure(volume, density):
#     if volume <= straw_volume:
#         height = volume / straw_area
#         weight = height * straw_area * density * 9.81
#         pressure = weight / straw_area
#         pressure_ratio = pressure / ambient_pressure
#         air_volume = prime_volume - volume
#         pump_volume = (pressure_ratio * air_volume) + volume
#     if volume <= 


ambient_pressure = height * density * 9.81