import os
import sys
import time
import signal
import pathlib
import shutil
import json
import argparse
import websocket
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import pygame
from helpers import *


def signal_handler(sig, frame):
    print('SIG Handler: ' + str(sig), flush=True)
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

new_dir = 'T:\\programming\\drink_maker_vtuber_output'
old_dir = 'T:\\programming\\drink_maker_vtuber_output\\old'

video_index = 0

def move_old_video(file):
    src_path = os.path.join(new_dir, file)
    dst_path = os.path.join(old_dir, file)
    shutil.move(src_path, dst_path)

files = os.listdir(new_dir)
# for file in files:
#     move_old_video(file)

curr_order = 0
curr_part = 0

next_order = 0
next_part = 0

next_wav = f'order_{next_order}_part_{next_part}.wav'

def play_next_video():
    files = os.listdir(new_dir)
    for file_name in files:
        if file_name[-4:] == '.wav':
            print(file_name)


class MyHandler(FileSystemEventHandler):
    def on_created(self, event):
        global next_order, next_part, next_wav
        print(f'event type: {event.event_type}  path : {event.src_path}')
        # files = os.listdir(new_dir)
        name = os.path.basename(event.src_path)
        if name[-4:] == '.wav':
            name = name[:-4]
            arr = name.split('_')
            if len(arr) == 5:
                order = int(arr[1])
                part = int(arr[3])
                total = int(arr[4])
                if part == 0 and order > curr_order:
                    next_order = order
                    next_part = part
                    next_wav = f'order_{next_order}_part_{next_part}.wav'



event_handler = MyHandler()
observer = Observer()
observer.schedule(event_handler, path=new_dir, recursive=False)
observer.start()


############################################

PORT = 8766
drinkr_server = '192.168.86.54' # drinkr
if is_ray():
    drinkr_server = '192.168.86.210'
if is_andrews_main_computer() and args.testing:
    # drinkr_server = '192.168.86.69'
    drinkr_server = '192.168.86.54'
print_cyan(f'will connect to {drinkr_server}')


def drinkr_on_message(wsapp, message):
    try:
        message = json.loads(message)
        if 'drinks' in message and 'ingredients' in message:
            print_blue('Got drinkmaker drinks and ingredients')
        if 'uuid' in message and 'name' in message:
            print(f'got message from drinkmaker "{message}"')
            print_green('vtube time!')
    except:
        print_stacktrace()


def drinkr_on_open(wsapp):
    global connected_to_drinkr_server
    connected_to_drinkr_server = True
    print_blue('Is connected to drinkmaker!')
    msg = {
        'uuid': f'listener-{random_letters(10)}',
        'type': 'query',
        'agent': 'python',
    }
    try:
        wsapp.send(json.dumps(msg))
    except:
        print_stacktrace()

def drinkr_on_close(wsapp):
    global connected_to_drinkr_server
    connected_to_drinkr_server = False

def drinkr_on_error(wsapp, error):
    global connected_to_drinkr_server
    connected_to_drinkr_server = False
    print_red('drinkr_on_error, retrying in 1 second...')


drinkr_client = None
def try_make_drinkr_connection():
    global drinkr_client
    drinkr_client = websocket.WebSocketApp(f"ws://{drinkr_server}:{PORT}", on_error=drinkr_on_error, on_open=drinkr_on_open, on_message=drinkr_on_message, on_close=drinkr_on_close)
    try:
        drinkr_client.run_forever(ping_interval=10, ping_timeout=9, ping_payload="{\"ok\": \"ok2\"}") 
    except Exception as e:
        # import traceback
        # traceback.format_exc()
        print_red(f'drinkr_client.run_forever EXCEPTION: {e}')

while True:
    # try_make_drinkr_connection()
    time.sleep(1)