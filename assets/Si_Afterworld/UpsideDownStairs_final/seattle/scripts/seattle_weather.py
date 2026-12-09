"""Read NOAA LCD observations and calculate the storyboard weather state."""
from pathlib import Path
import csv
import math

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'seattle_weather.csv'
FPS = 24
STEP_SECONDS = 2


def load(path=DATA):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        table = list(csv.DictReader(stream))
    if len(table) < 2:
        raise ValueError('Select at least two consecutive NOAA records.')
    return [{**row, 'rain': float(row['HourlyPrecipitation']) * 25.4,
             'visibility_km': float(row['HourlyVisibility']) * 1.609344,
             'wind_mps': float(row['HourlyWindSpeed']) * .44704,
             'bearing': float(row['HourlyWindDirection'])} for row in table]


def states(rows):
    wetness = 0.
    distance = [row['visibility_km'] for row in rows]
    max_vis, min_vis = max(distance), min(distance)
    for frame in range(len(rows) * STEP_SECONDS * FPS):
        position = min(len(rows)-1., frame/(FPS*STEP_SECONDS))
        index = int(position)
        left, right = rows[index], rows[min(index+1, len(rows)-1)]
        t = position-index
        t = t*t*(3-2*t)
        rain = left['rain'] + (right['rain']-left['rain'])*t
        visibility = left['visibility_km'] + (right['visibility_km']-left['visibility_km'])*t
        bearing = math.radians(left['bearing'] + (right['bearing']-left['bearing'])*t)
        wind = left['wind_mps'] + (right['wind_mps']-left['wind_mps'])*t
        haze = (max_vis-visibility)/max(.1, max_vis-min_vis)
        intensity = min(1., rain/1.27)
        wetness += (1-wetness)*intensity*.065-wetness*(1-intensity)*.013
        yield {'frame': frame, 'record': index, 'rain_mm': rain, 'visibility_km': visibility,
               'intensity': intensity, 'haze': haze, 'wetness': wetness,
               'east': -math.sin(bearing)*wind, 'north': -math.cos(bearing)*wind}
