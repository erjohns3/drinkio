import serial
import time
import sys
import asyncio

scale_serial = serial.Serial(
    port='COM3',
    baudrate = 115200,
    parity=serial.PARITY_NONE,
    stopbits=serial.STOPBITS_ONE,
    bytesize=serial.EIGHTBITS,
    timeout=0,
    write_timeout=0
)

# history = [0] * 50
# total = 0

SCALE_MULT = 365.19 / 256141.5


async def scale_read():
    while True:
        wait = 0
        scale_serial.write(bytearray([1]))
        while True:
            if scale_serial.in_waiting == 4:
                data = scale_serial.read(4)
                raw = data[0] + (data[1] << 8) + (data[2] << 16) + (data[3] << 24)
                return raw * SCALE_MULT
            if wait >= 50:
                break
            wait += 1
            await asyncio.sleep(0.1)


# for i in range(len(history)):
#     data = scale_serial.read(4)
#     raw = data[0] + (data[1] << 8) + (data[2] << 16) + (data[3] << 24)
#     total -= history[i % len(history)]
#     history[i % len(history)] = raw
#     total += history[i % len(history)]
#     i += 1
#     avg = total / min(i, len(history))
#     offset = avg
#     print(f'{i}: curr: {raw:.2f}, avg: {avg:.2f}')

# print(f'offset: {offset}')

# history = [0] * 50
# total = 0

# i = 0
# while True:
#     data = scale_serial.read(4)
#     raw = data[0] + (data[1] << 8) + (data[2] << 16) + (data[3] << 24)
#     raw -= offset
#     raw *= mult
#     total -= history[i % len(history)]
#     history[i % len(history)] = raw
#     total += history[i % len(history)]
#     i += 1
#     avg = total / min(i, len(history))
#     print(f'{i}: curr: {raw:.2f}, avg: {avg:.2f}')


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--testing', action='store_true', default=False)
    parser.add_argument('--nocal', action='store_true', default=False)
    parser.add_argument('--pos', nargs="*")
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    async def start_async():
        while True:
            mass = await scale_read()
            print(f'mass: {mass:.2f}')

    asyncio.run(start_async())