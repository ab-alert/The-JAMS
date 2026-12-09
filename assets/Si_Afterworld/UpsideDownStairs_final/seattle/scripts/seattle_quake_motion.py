"""USGS Nisqually ground motion and its mapping to the Composer sequence."""
import argparse
import csv
import math
from pathlib import Path
import re
import zipfile


ROOT = Path(__file__).resolve().parents[1]
MOTION = ROOT / 'data' / 'nisqually_2001_seattle_7027.csv'
FPS = 24
FRAME_COUNT = 360
QUAKE_START = 5.75
RECORD_START = 17.75
RECORD_RATE = 1.75


def extract(archive):
    values = []
    with zipfile.ZipFile(archive) as source:
        # Recorder 0727, west-to-east, south-to-north and vertical components.
        for channel in 'cab':
            lines = source.read(f'0727{channel}_a.smc').decode('ascii').splitlines()
            integers = [int(v) for line in lines[11:17] for v in line.split()]
            rate = float(lines[17].split()[1])
            samples = [float(v) for line in lines[27+integers[15]:]
                       for v in re.findall(r'[+-]?\d*\.\d+[Ee][+-]?\d+', line)]
            if rate != 200.0 or len(samples) != integers[16]:
                raise ValueError('Unexpected USGS sample rate or record length.')
            values.append(samples)
    with MOTION.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('record_seconds', 'east_cm_s2', 'north_cm_s2', 'up_cm_s2'))
        for i in range(15*200, 35*200+1):
            writer.writerow((f'{i/200:.3f}', *(f'{channel[i]:.5f}' for channel in values)))


def smooth(a, b, time):
    t = max(0., min(1., (time-a)/(b-a)))
    return t*t*(3.-2.*t)


def motion():
    with MOTION.open(newline='', encoding='utf-8') as stream:
        rows = list(csv.reader(stream))
    data = [tuple(map(float,row)) for row in rows[1:]]
    start = data[0][0]
    count = len(data)
    envelope = 0.
    for frame in range(FRAME_COUNT):
        t = frame/FPS
        record_time = RECORD_START + max(0.,t-QUAKE_START)*RECORD_RATE
        i = min(count-1, round((record_time-start)*200))
        nearby = data[max(0,i-8):min(count,i+9)]
        acceleration = tuple(sum(row[column] for row in nearby)/len(nearby)
                             for column in (1,2,3))
        span = data[max(0,i-55):min(count,i+56)]
        rms = math.sqrt(sum(e*e+n*n+u*u for _,e,n,u in span)/len(span))
        gate = smooth(QUAKE_START,QUAKE_START+.27,t)
        level = gate*min(1.,rms/27.)
        coefficient = .50 if level > envelope else .13
        envelope += (level-envelope)*coefficient
        yield t, record_time, tuple(gate*v for v in acceleration), envelope


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('usgs_corrected_zip', type=Path)
    extract(parser.parse_args().usgs_corrected_zip)
