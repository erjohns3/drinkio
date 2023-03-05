import time
import signal
import json
import sys

# !TODO replace with this (https://github.com/aaugustin/websockets)
import websocket

from helpers import *



signal.signal(signal.SIGINT, signal.SIG_DFL)
if signal.signal(signal.SIGINT, signal.SIG_DFL):
    sys.exit()




PORT = 8766
drinkr_server = '192.168.86.33' # drinkr
if is_ray():
    drinkr_server = '192.168.86.210'
print_cyan(f'will connect to {drinkr_server}')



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
    time.sleep(1)
    # !TODO fix the error: "dj_client.run_forever EXCEPTION: maximum recursion depth exceeded while calling a Python object", make non_recursive
    try_make_drinkr_connection()


def drinkr_on_message(wsapp, message):
    try:
        message = json.loads(message)
        if 'drinks' in message and 'ingredients' in message:
            print_blue('Got drinkmaker drinks and ingredients')
        if 'status' in message:
            print(message['status'])
            if message['status']['makerState'] == 'POURING':
                print_blue('old shit, someone poured wrong port')
        if 'uuid' in message and 'name' in message:
            print(message)
            print_green('vtube time!')

    except:
        print_stacktrace()


dj_client = None
def try_make_drinkr_connection():
    global dj_client
    dj_client = websocket.WebSocketApp(f"ws://{drinkr_server}:{PORT}", on_error=drinkr_on_error, on_open=drinkr_on_open, on_message=drinkr_on_message, on_close=drinkr_on_close)
    try:
        dj_client.run_forever(ping_interval=10, ping_timeout=9, ping_payload="{\"ok\": \"ok2\"}") 
    except Exception as e:
        # import traceback
        # traceback.format_exc()
        print_red(f'dj_client.run_forever EXCEPTION: {e}')
        exit()

try_make_drinkr_connection()
