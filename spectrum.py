"""Continuous Waybar spectrum from the default output monitor, never a mic."""
import json
import math
import os
import select
import struct
import subprocess
import sys
import time

RATE = 16000
SIZE = 512  # 32 ms per frame
FRAME = struct.Struct(f'<{SIZE}h')
BANDS = (2, 4, 6, 9, 13, 19, 28, 41, 59, 86, 124, 178, 256)
BLOCKS = '▁▂▃▄▅▆▇█'
IDLE = BLOCKS[0] * (len(BANDS)-1)
WINDOW = [math.sin(math.pi*i/SIZE)**2 for i in range(SIZE)]
BITS = SIZE.bit_length()-1
ORDER = [int(f'{i:0{BITS}b}'[::-1], 2) for i in range(SIZE)]
ROOTS = [complex(math.cos(-math.tau*i/SIZE), math.sin(-math.tau*i/SIZE))
         for i in range(SIZE//2)]


def spectrum(samples):
    """Windowed radix-2 FFT, then RMS magnitude in logarithmic bands."""
    bins = [samples[i]*WINDOW[i] for i in ORDER]
    half = 1
    while half < SIZE:
        step = 2*half
        for base in range(0,SIZE,step):
            for offset in range(half):
                i = base+offset
                odd = bins[i+half]*ROOTS[offset*(SIZE//step)]
                bins[i],bins[i+half] = bins[i]+odd,bins[i]-odd
        half = step
    return [math.sqrt(sum(abs(x)**2 for x in bins[a:b])/(b-a))/(SIZE*8192)
            for a,b in zip(BANDS,BANDS[1:])]


class Meter:
    def __init__(self,sensitivity):
        self.levels = [0.0]*len(IDLE)
        self.peak = 0.003
        self.boost = 4*math.log10(max(1,min(150,sensitivity)))

    def update(self,samples):
        values = spectrum(samples) if any(samples) else [0.0]*len(IDLE)
        # Follow peaks immediately, recover gain slowly (~1.3 s). Keep a
        # floor so silence and low-level output noise never get amplified.
        # Leave headroom for a sustained lead instrument. A broadband
        # passage needs more headroom than a single narrow peak.
        rms = math.sqrt(sum(v*v for v in values)/len(values))
        self.peak = max(0.003,self.peak*0.976,max(values),2.5*rms)
        for i,value in enumerate(values):
            db = 20*math.log10(max(value,1e-9)/self.peak)
            level = max(0,1+(db+self.boost)/34) if value>0.0001 else 0
            # Compress the top end instead of clipping all hot bands to 1.
            target = level if level<=0.70 else 0.70+0.21*math.tanh((level-0.70)/0.21)
            speed = 0.52 if target>self.levels[i] else 0.24
            self.levels[i] += speed*(target-self.levels[i])
        return ''.join(BLOCKS[round(7*x)] for x in self.levels)


def emit(frame):
    print(json.dumps({'text': '' if frame == IDLE else frame}), flush=True)


def run(sensitivity):
    meter = Meter(sensitivity)
    cmd = ['parec','--device=@DEFAULT_MONITOR@','--raw','--format=s16le',
           '--channels=1',f'--rate={RATE}','--latency-msec=50','--process-time-msec=16']
    previous = IDLE
    heartbeat = time.monotonic()+1
    pending = bytearray()
    emit(IDLE)
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,bufsize=0) as stream:
        try:
            while True:
                ready,_,_ = select.select([stream.stdout],[],[],0.1)
                if not ready:
                    # A suspended sink may stop sending samples entirely.
                    pending.clear()
                    meter = Meter(sensitivity)
                    text = IDLE
                else:
                    chunk = os.read(stream.stdout.fileno(),FRAME.size-len(pending))
                    if not chunk:
                        emit(IDLE)
                        return
                    pending.extend(chunk)
                    if len(pending)<FRAME.size:
                        continue
                    text = meter.update(FRAME.unpack(pending))
                    pending.clear()
                # Detect a closed Waybar pipe even when the sink is idle.
                if text != previous or time.monotonic() >= heartbeat:
                    heartbeat = time.monotonic()+1
                    emit(text)
                    previous = text
        finally:
            stream.terminate()


if __name__ == '__main__':
    try:
        run(int(sys.argv[1]))
    except BrokenPipeError:
        pass
