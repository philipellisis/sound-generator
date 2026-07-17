from flask import Flask, jsonify, request, send_from_directory
import sounddevice as sd
import numpy as np
import threading

app = Flask(__name__)

SAMPLE_RATE = 44100

state = {
    'frequency': 440.0,
    'volume':    0.5,
    'channels':  [0, 1],
    'waveform':  'sine',
}
_phase  = np.float64(0)
_stream = None
_lock   = threading.Lock()


def _audio_callback(outdata, frames, _time, _status):
    global _phase
    with _lock:
        freq     = state['frequency']
        vol      = state['volume']
        channels = list(state['channels'])
        waveform = state['waveform']

    t = (_phase + np.arange(frames, dtype=np.float64)) / SAMPLE_RATE

    if waveform == 'sine':
        sig = np.sin(2 * np.pi * freq * t)
    elif waveform == 'square':
        sig = np.sign(np.sin(2 * np.pi * freq * t))
    elif waveform == 'sawtooth':
        sig = 2.0 * ((freq * t) % 1.0) - 1.0
    elif waveform == 'triangle':
        sig = 2.0 * np.abs(2.0 * ((freq * t) % 1.0) - 1.0) - 1.0
    else:
        sig = np.zeros(frames)

    outdata.fill(0)
    for ch in channels:
        if 0 <= ch < outdata.shape[1]:
            outdata[:, ch] = sig * vol * 0.8

    _phase += frames


@app.route('/')
def index():
    return send_from_directory('.', 'index.html')


@app.route('/info')
def info():
    dev = sd.query_devices(kind='output')
    return jsonify({
        'device':   dev['name'],
        'channels': int(dev['max_output_channels']),
    })


@app.route('/play', methods=['POST'])
def play():
    global _stream, _phase
    data = request.json or {}
    with _lock:
        for k in ('frequency', 'volume', 'channels', 'waveform'):
            if k in data:
                state[k] = data[k]

    if _stream is None or not _stream.active:
        _phase = np.float64(0)
        dev = sd.query_devices(kind='output')
        num_ch = min(8, int(dev['max_output_channels']))
        _stream = sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=num_ch,
            callback=_audio_callback,
            dtype='float32',
        )
        _stream.start()
        return jsonify({'status': 'playing', 'device_channels': num_ch})

    return jsonify({'status': 'already_playing'})


@app.route('/stop', methods=['POST'])
def stop():
    global _stream
    if _stream:
        _stream.stop()
        _stream.close()
        _stream = None
    return jsonify({'status': 'stopped'})


@app.route('/update', methods=['POST'])
def update():
    data = request.json or {}
    with _lock:
        for k in ('frequency', 'volume', 'channels', 'waveform'):
            if k in data:
                state[k] = data[k]
    return jsonify({'status': 'ok'})


if __name__ == '__main__':
    dev = sd.query_devices(kind='output')
    max_ch = int(dev['max_output_channels'])
    print(f"\nOutput device : {dev['name']}")
    print(f"Max channels  : {max_ch}")
    if max_ch < 8:
        print("NOTE: fewer than 8 channels detected.")
        print("      In Windows Sound settings, configure your device for 7.1 Surround.")
    print("\nOpen http://localhost:5000 in your browser\n")
    app.run(host='127.0.0.1', port=5000, debug=False)
