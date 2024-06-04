import pigpio

pi = pigpio.pi()

from arm_control import *
from straw_control import *
from pump_control import *

arm_disable()
pump_disable()
straw_disable()
