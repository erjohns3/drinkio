import pyaudio
import time

FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
CHUNK = 1024
RECORD_SECONDS = 3

def main():
    pa = pyaudio.PyAudio()

    # show default input device
    try:
        mic = pa.get_default_input_device_info()
        print(f"→ Input device: {mic['name']} (index {mic['index']})")
    except Exception as e:
        print(f"No default input device: {e}")
        pa.terminate()
        return

    # show default output device
    try:
        spk = pa.get_default_output_device_info()
        print(f"→ Output device: {spk['name']} (index {spk['index']})")
    except Exception as e:
        print(f"No default output device: {e}")
        pa.terminate()
        return

    # open input stream
    stream_in = pa.open(format=FORMAT,
                        channels=CHANNELS,
                        rate=RATE,
                        input=True,
                        frames_per_buffer=CHUNK)
    print(f"Recording {RECORD_SECONDS} seconds...")

    frames = []
    for _ in range(int(RATE / CHUNK * RECORD_SECONDS)):
        data = stream_in.read(CHUNK, exception_on_overflow=False)
        frames.append(data)
    stream_in.stop_stream()
    stream_in.close()
    print("Recording complete.")

    # play back
    stream_out = pa.open(format=FORMAT,
                         channels=CHANNELS,
                         rate=RATE,
                         output=True)
    print("Playing back...")
    for chunk in frames:
        stream_out.write(chunk)
    stream_out.stop_stream()
    stream_out.close()

    pa.terminate()
    print("Done.")

if __name__ == "__main__":
    main()