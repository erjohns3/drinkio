import time
import board
import adafruit_mprls

i2c = board.I2C()
mpr = adafruit_mprls.MPRLS(i2c, psi_min=0, psi_max=25)

low = 100000
high = -1
diff = -1

while True:
    curr = mpr.pressure
    if curr < low:
        low = curr
        # print(f'low (hPa): {curr}')
    if curr > high:
        high = curr
        # print(f'high (hPa): {curr}')
    if high - low > diff:
        diff = high - low
        # print(f'--------diff (hPa): {diff}')
    print(f'pressure (hPa): {curr}')
    time.sleep(0.1)