import asyncio
import traceback
import json
import websockets

import pyaudio

from google import genai
from google.genai import types

FORMAT = pyaudio.paInt16
CHANNELS = 1
SEND_SAMPLE_RATE = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE = 1024

MODEL = "models/gemini-2.5-flash-preview-native-audio-dialog"

DEFAULT_MODE = "none"

client = genai.Client(
    http_options={"api_version": "v1beta"},
    api_key="***REMOVED***",
)

with open("recipes.json", "r") as f:
    recipes_text = json.dumps(json.load(f), indent=4)


async def handle_function_call(function_call):
    func_name = getattr(function_call, 'name', None) or getattr(function_call, 'function_name', None) or getattr(function_call, 'tool_name', None)
    if func_name == "drink_order":
        # Extract parameters from the function call
        params = function_call.args if hasattr(function_call, 'args') else {}
        
        # Call the actual function
        result = drink_order(
            name=params.get('name'),
            ingredients=params.get('ingredients'),
            carbonation=params.get('carbonation', 0)
        )
        
        return result
    else:
        return f"Unknown function: {func_name}"


tools = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="drink_order",
                description="This function should be called whenever a customer orders a drink",
                parameters=genai.types.Schema(
                    type = genai.types.Type.OBJECT,
                    properties = {
                        "name": genai.types.Schema(
                            type = genai.types.Type.STRING,
                            description = "name of drink if applicable",
                        ),
                        "ingredients": genai.types.Schema(
                            type = genai.types.Type.OBJECT,
                            description = "dictionary of ingredients where the key is the name of the ingredient and the value is the amount in oz, should match the recipe in the recipes json unless specified otherwise",
                            properties = {
                            },
                        ),
                        "carbonation": genai.types.Schema(
                            type = genai.types.Type.NUMBER,
                            description = "carbonation percentage, should match the recipe in the recipes json unless specified otherwise",
                        ),
                    },
                ),
            ),
        ]
    ),
]

CONFIG = types.LiveConnectConfig(
    response_modalities=[
        "AUDIO",
    ],
    media_resolution="MEDIA_RESOLUTION_MEDIUM",
    speech_config=types.SpeechConfig(
        voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
        )
    ),
    context_window_compression=types.ContextWindowCompressionConfig(
        trigger_tokens=25600,
        sliding_window=types.SlidingWindow(target_tokens=12800),
    ),
    tools=tools,
    system_instruction=types.Content(
        parts=[types.Part.from_text(text=f"""You're a bartender who takes drink orders from customers. You have access to the following drink recipes with ingredients measured in ounces:

            {recipes_text}

            When a customer orders a drink, use the exact recipe from this list by default. Quickly and concisely ask for an order confirmation without mentioning the recipe to make sure you heard it correctly. When a customer confirms the order, call the drink_order function and . Only say the recipe if the customer asks for it. You don't need to ask if they want the standard version, just use the standard recipe by default. If they ask for modifications or specify different amounts, you can adjust accordingly. The recipes include carbonation levels and all necessary ingredients. """)],
        role="user"
    ),
)

pya = pyaudio.PyAudio()

in_queue = None
out_queue = None
session = None
audio_stream = None
run_task = None


async def send_realtime():
    while True:
        msg = await out_queue.get()
        await session.send_realtime_input(media=msg)


async def listen_audio():
    global audio_stream
    mic_info = pya.get_default_input_device_info()
    audio_stream = await asyncio.to_thread(
        pya.open,
        format=FORMAT,
        channels=CHANNELS,
        rate=SEND_SAMPLE_RATE,
        input=True,
        input_device_index=mic_info["index"],
        frames_per_buffer=CHUNK_SIZE,
    )
    kwargs = {}
    while True:
        data = await asyncio.to_thread(audio_stream.read, CHUNK_SIZE, **kwargs)
        await out_queue.put({"data": data, "mime_type": "audio/pcm"})
        

async def receive_audio():
    while True:
        try:
            turn = session.receive()
            async for response in turn:
                if data := response.data:
                    in_queue.put_nowait(data)
                    continue
                if text := response.text:
                    print(text, end="")
                    continue
                        # Handle function calls from the AI model - check for various function call attributes
                function_call = None
                if hasattr(response, 'tool_call') and response.tool_call:
                    function_call = response.tool_call
                elif hasattr(response, 'function_call') and response.function_call:
                    function_call = response.function_call
                elif hasattr(response, 'tool_calls') and response.tool_calls:
                    function_call = response.tool_calls[0] if response.tool_calls else None
                elif hasattr(response, 'executable_code') and response.executable_code:
                    # Try to extract function call from executable code
                    continue
                
                if function_call:
                    if hasattr(function_call, 'function_calls'):
                        function_call = function_call.function_calls[0]
                    
                    func_name = (
                        getattr(function_call, 'name', None)
                        or getattr(function_call, 'function_name', None)
                        or getattr(function_call, 'tool_name', None)
                    )
                    print(f"Function call received: {func_name}")
                    try:
                        result = await handle_function_call(function_call)
                        
                        func_response = types.FunctionResponse(
                            name=func_name,
                            id=getattr(function_call, 'id', None),
                            response={"result": result},
                        )
                        await session.send_tool_response(
                            function_responses=func_response
                        )
                    except Exception as e:
                        print(f"Error handling function call: {e}")
                        traceback.print_exc()
                        error_response = types.FunctionResponse(
                            name=func_name,
                            id=getattr(function_call, 'id', None),
                            response={"error": str(e)},
                        )
                        await session.send_tool_response(
                            function_responses=error_response
                        )
        except websockets.exceptions.ConnectionClosedError as e:
            print(f"Receive audio connection closed: {e}")
            break
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"Receive audio error: {e}")
            traceback.print_exc()
            break

        while not in_queue.empty():
            in_queue.get_nowait()
        

async def play_audio():
    stream = await asyncio.to_thread(
        pya.open,
        format=FORMAT,
        channels=CHANNELS,
        rate=RECEIVE_SAMPLE_RATE,
        output=True,
    )
    while True:
        bytestream = await in_queue.get()
        await asyncio.to_thread(stream.write, bytestream)


async def run():
    global session, in_queue, out_queue
    try:
        async with (
            client.aio.live.connect(model=MODEL, config=CONFIG) as client_session,
        ):
            session = client_session

            in_queue = asyncio.Queue()
            out_queue = asyncio.Queue(maxsize=5)

            send_task = asyncio.create_task(send_realtime())
            listen_task = asyncio.create_task(listen_audio())
            receive_task = asyncio.create_task(receive_audio())
            play_task = asyncio.create_task(play_audio())

            await send_task
            await listen_task
            await receive_task
            await play_task
            raise asyncio.CancelledError("User requested exit")

    except asyncio.CancelledError:
        pass
    except ExceptionGroup as EG:
        audio_stream.close()
        traceback.print_exception(EG)


def start(func):
    global run_task, drink_order
    drink_order = func
    run_task = asyncio.create_task(run())


async def stop():
    if run_task != None and not run_task.done():
        run_task.cancel()
        try:
            await run_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    import signal

    def signal_handler(sig, frame):
        print('Ctrl+C')
        exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    def callback(name=None, ingredients=None, carbonation=0):
        print(f"\n🍹 DRINK ORDER RECEIVED 🍹")
        print(f"Drink Name: {name}")
        print(f"Ingredients: {ingredients}")
        print(f"Carbonation: {carbonation}%")
        return f"Order confirmed: {name} with {ingredients}"

    async def app():
        while True:
            await asyncio.to_thread(input, 'Start?')
            start(callback)
            await asyncio.to_thread(input, 'Stop?')
            await stop()

    asyncio.run(app())