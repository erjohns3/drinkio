import pigpio

pi = pigpio.pi()

motor_enable_pins = [5, 23, 22]

for motor in range(3):
    pi.set_mode(motor_enable_pins[motor], pigpio.OUTPUT)
    pi.write(motor_enable_pins[motor], 1)
