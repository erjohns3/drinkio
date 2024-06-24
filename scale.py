import serial
import time
import sys
import asyncio

scale_serial = serial.Serial(
    port='/dev/ttyUSB0',
    baudrate = 115200,
    parity=serial.PARITY_NONE,
    stopbits=serial.STOPBITS_ONE,
    bytesize=serial.EIGHTBITS,
    timeout=10,
    write_timeout=10
)

while not scale_serial.is_open:
    print(f'waiting...')
    time.sleep(0.5)


SCALE_MULT = 0.0014257353845433091

# async def scale_read(count=1):
#     while True:
#         wait = 0
#         scale_serial.write(bytearray([count]))
#         while True:
#             if scale_serial.in_waiting == 4:
#                 data = scale_serial.read(4)
#                 raw = data[0] + (data[1] << 8) + (data[2] << 16) + (data[3] << 24)
#                 return raw * SCALE_MULT
#             if wait >= count * 20:
#                 break
#             wait += 1
#             await asyncio.sleep(0.01)


def scale_read(count=1):
    scale_serial.write(bytearray([count]))
    data = scale_serial.read(4)
    raw = data[0] + (data[1] << 8) + (data[2] << 16) + (data[3] << 24)
    return raw * SCALE_MULT


def scale_close():
    scale_serial.close()


if __name__ == "__main__":
    import signal

    def signal_handler(sig, frame):
        print('exiting...')
        scale_close()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    async def start_async():
        while True:
            mass = scale_read(5) - 6122709.50
            print(f'mass: {mass:.2f}')

    asyncio.run(start_async())