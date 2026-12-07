"""Deterministic artistic responses to the measured USGS station 7027 record.

The measured variables are acceleration, not camera displacement or damage.
All response gains and thresholds below are authored visual mappings.
"""
from pathlib import Path
import csv
import hashlib
import json
import math

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'data' / 'nisqually_2001_seattle_7027.csv'
FPS, FRAME_COUNT = 24, 432
QUAKE_START, RECORD_START, PLAYBACK_RATE = 5.75, 17.75, 1.75


def load_samples():
    with INPUT.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        columns = ('record_seconds', 'east_cm_s2', 'north_cm_s2', 'up_cm_s2')
        if tuple(reader.fieldnames or ()) != columns:
            raise ValueError('Unexpected seismic CSV fields')
        rows = [tuple(float(row[key]) for key in columns) for row in reader]
    if len(rows) != 4001 or any(not math.isfinite(v) for row in rows for v in row):
        raise ValueError('Expected 4001 finite 200 Hz samples')
    if any(abs(b[0]-a[0]-.005)>1e-8 for a,b in zip(rows,rows[1:])):
        raise ValueError('The source time series is not uniformly sampled at 200 Hz')
    return rows


def responses(samples=None, gain=1.):
    rows = samples if samples is not None else load_samples()
    gain = float(gain)
    if not 0 <= gain <= 2:
        raise ValueError('Artistic response gain must be between 0 and 2')
    envelope, cumulative, tripped = 0., 0., False
    result = []
    for frame in range(FRAME_COUNT):
        t = frame/FPS
        record_t = min(rows[-1][0], RECORD_START+max(0.,t-QUAKE_START)*PLAYBACK_RATE)
        index = min(len(rows)-1, max(0, round((record_t-rows[0][0])*200)))
        gate = min(1., max(0., (t-QUAKE_START)/.27))
        gate = gate*gate*(3-2*gate)
        nearby = rows[max(0,index-8):min(len(rows),index+9)]
        e,n,u = [gate*sum(row[col] for row in nearby)/len(nearby) for col in (1,2,3)]
        window = rows[max(0,index-55):min(len(rows),index+56)]
        rms = gate*math.sqrt(sum(row[1]**2+row[2]**2+row[3]**2 for row in window)/len(window))
        level = min(1., rms/27.)*gain
        envelope += (level-envelope)*(.5 if level>envelope else .13)
        cumulative += max(0., envelope-.25)/FPS
        tripped = tripped or cumulative>=.36
        # Acceleration controls signed motion. RMS controls magnitude/visibility.
        result.append({'frame':frame, 'screen_seconds':t, 'record_seconds':record_t,
            'east_cm_s2':e, 'north_cm_s2':n, 'up_cm_s2':u,
            'rms_cm_s2':rms, 'strength':envelope, 'cumulative_shaking':cumulative,
            'alarm':tripped, 'fixture_pitch_deg':n*.11*gain,
            'fixture_roll_deg':-e*.13*gain,
            'lamp_emission':.20+(5.0*envelope if tripped else .15*envelope),
            'dust_density':.027*envelope**1.4,
            'camera_offset_m':[.0025*e*gain, .0018*n*gain, .0012*u*gain]})
    return result


def export_mapping():
    rows = load_samples()
    outputs = responses(rows)
    target = ROOT/'data'/'usgs_scene_response.csv'
    with target.open('w',newline='',encoding='utf-8') as stream:
        columns = [key for key in outputs[0] if key!='camera_offset_m']+['camera_x_m','camera_y_m','camera_z_m']
        writer=csv.DictWriter(stream,fieldnames=columns)
        writer.writeheader()
        for row in outputs:
            current={key:value for key,value in row.items() if key!='camera_offset_m'}
            current.update(zip(columns[-3:],row['camera_offset_m']))
            writer.writerow(current)
    first_alarm=next((r['screen_seconds'] for r in outputs if r['alarm']),None)
    manifest={'dataset':'USGS NSMP, 2001 Nisqually earthquake, Seattle Fire Station 28',
        'station':7027,'recorder':727,'sample_rate_hz':200,'rows':len(rows),
        'record_seconds':[rows[0][0],rows[-1][0]],'units':'cm/s^2',
        'input_file':INPUT.relative_to(ROOT).as_posix(),
        'input_sha256':hashlib.sha256(INPUT.read_bytes()).hexdigest(),
        'source_url':'https://escweb.wr.usgs.gov/nsmp-data/data_sets/20010228_1.html',
        'station_table_url':'https://escweb.wr.usgs.gov/nsmp-data/recent_events/20010228_1_peaks.html',
        'corrected_archive_url':'https://ca.water.usgs.gov/nsmp/20010228_1/zips/20010228_1_corr.zip',
        'component_files':{'east':'0727c_a.smc','north':'0727a_a.smc','up':'0727b_a.smc'},
        'replay':{'fps':FPS,'frame_count':FRAME_COUNT,'start_screen_seconds':QUAKE_START,
            'start_record_seconds':RECORD_START,'time_compression':PLAYBACK_RATE,
            'signed_filter_samples':17,'rms_window_samples':111,'rms_normalizer_cm_s2':27.},
        'mapping':{'fixture':'pitch=north*0.11 deg, roll=-east*0.13 deg',
            'alarm':'integral(max(strength-0.25,0),dt) >= 0.36',
            'emission':'0.20 + 5.0*strength after alarm threshold',
            'dust':'0.027 * strength^1.4',
            'camera':'offset=[0.0025*east,0.0018*north,0.0012*up] m; small rotation'},
        'first_alarm_screen_seconds':first_alarm,
        'mapping_csv':target.relative_to(ROOT).as_posix(),
        'interpretation':'Artistic transfer of a measured station record. Not a site-specific ground displacement or engineering damage prediction. Existing tower release times remain authored.'}
    (ROOT/'data'/'usgs_dataset_mapping.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return manifest


if __name__=='__main__':
    print(json.dumps(export_mapping()))
