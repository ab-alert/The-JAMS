"""Finish the Composer district render with spatial dust and recorded impacts."""
import argparse
from pathlib import Path
import random
import subprocess

import numpy as np
from PIL import Image, ImageFilter

from build_seattle_district_collapse import BUILDINGS, DISTRICT, SCENE
from finish_seattle_game_cinematic import CUT, END, FPS, RENDERS, ROOT, SIZE, START, Puff, encoder_options, graphic, overlay_graphic
from finish_seattle_overcast import Overcast, film_lut, smooth
from mix_seattle_field_recordings import AUDIO, LENGTH, SAMPLE_RATE, STREET_START, Takes, acoustic_position, ground_roll, master, motion, place, ramp, shoes, structures


RUN = ROOT/'.local'/'seattle_district'
OUTPUT = RENDERS/'Seattle_The_Escape_District_Collapse_1080p.mp4'
WAV = AUDIO/'Seattle_District_Collapse_Field_Earthquake.wav'


def rooftop_grade():
    table = film_lut()
    def transfer(r,g,b):
        index = 3*(r+g*33+b*33*33)
        rgb = [c/32 for c in (r,g,b)]
        light = .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
        warm = smooth(.07,.26,rgb[0]-rgb[2])*smooth(.17,.43,light)
        original = .12+warm*.58
        return tuple(c*original+table.table[index+i]*(1.-original) for i,c in enumerate(rgb))
    return ImageFilter.Color3DLUT(33,[c for b in range(33) for g in range(33) for r in range(33)
                                      for c in transfer(r,g,b)])


class DistrictFinish:
    def __init__(self, cached_roof=None):
        credit = ROOT/'assets'/'seattle'/'Assets'/'cesium_map_attribution_1080p.png'
        self.street = Overcast(SCENE,RUN,credit)
        self.roof_grade = rooftop_grade()
        self.roof_data = graphic(25,'USGS GROUND MOTION','NISQUALLY 2001    /    STATION 7027',(70,80))
        self.events = []
        self.cached_roof = cached_roof
        self.last_native = END-1
        if cached_roof:
            while self.last_native>=CUT and not (RUN/'frames'/f'frame_{self.last_native:04d}.png').is_file():
                self.last_native-=1
            if self.last_native<15*FPS:
                raise ValueError('A cached roof tail can only follow the completed collapse.')
            if self.last_native<END-1:
                with Image.open(RUN/'frames'/f'frame_{self.last_native:04d}.png') as actual, \
                        Image.open(cached_roof/f'frame_{self.last_native:04d}.png') as cached:
                    self.seam = np.asarray(actual.convert('RGB'),dtype=np.int16)-np.asarray(cached.convert('RGB'),dtype=np.int16)
        atmosphere = self.street.atmosphere
        rng = random.Random(8084)
        for b in BUILDINGS:
            building = atmosphere.stage.GetPrimAtPath(DISTRICT+'/Buildings/'+b.name)
            failure = building.GetAttribute('quake:failureSeconds').Get()
            impact = building.GetAttribute('quake:impactSeconds').Get()
            self.events.append((b,failure,impact))
            # Make a low, widening pressure cloud followed by smaller dust puffs from falling floors.
            for i in range(11):
                angle = rng.uniform(-180.,180.)
                x,y = b.xy
                side = rng.uniform(-1.,1.)
                tall = i<3
                atmosphere.dust.append(Puff(
                    (x+side*b.size[0]*.4,y+rng.uniform(-.32,.32)*b.size[1],b.ground+(rng.uniform(7.,16.) if tall else 1.6)),
                    (rng.uniform(1.,4.)+side*3.5,rng.uniform(-3.,3.),rng.uniform(1.2,3.3)),
                    (failure if tall else impact)+rng.uniform(.04,.53),
                    rng.uniform(3.4,5.8),max(b.size)*rng.uniform(.29,.50),
                    rng.uniform(.32,.63) if tall else rng.uniform(.48,.73),
                    rng.randrange(len(atmosphere.stamps)),angle,
                ))

    def frame(self, number):
        if number<CUT:
            return self.street.frame(number)
        path = RUN/'frames'/f'frame_{number:04d}.png'
        if number>self.last_native:
            path = self.cached_roof/path.name
        with Image.open(path) as raw:
            plate = raw.convert('RGB')
        blend = 1.-smooth(self.last_native,self.last_native+14,number)
        if self.last_native<number and blend>0.:
            pixels = np.asarray(plate,dtype=np.int16)+np.rint(self.seam*blend).astype(np.int16)
            plate = Image.fromarray(np.clip(pixels,0,255).astype(np.uint8))
        image = plate.filter(self.roof_grade).convert('RGBA')
        image.alpha_composite(self.street.atmosphere.compose(number))
        t = number/FPS
        overlay_graphic(image,self.roof_data,smooth(9.80,10.17,t)*(1.-smooth(12.22,12.72,t)))
        image.alpha_composite(self.street.credit)
        return image.convert('RGB')

    def audio(self,ffmpeg):
        takes = Takes(ffmpeg)
        count = round(LENGTH*SAMPLE_RATE)
        t = np.arange(count,dtype=np.float64)/SAMPLE_RATE
        states = list(motion())
        shake = np.interp(t,[row[0] for row in states],[row[3] for row in states])
        shake *= np.exp(-np.maximum(0.,t-states[-1][0])*1.44)
        street = np.zeros((count,2),dtype=np.float64)
        roof = np.zeros_like(street)
        ground_roll(takes,t,shake,street,roof)
        shoes(takes,street)
        cameras = self.street.atmosphere.cameras
        structures(takes,cameras,street,roof)
        for i,(building,failure,impact) in enumerate(self.events):
            source = (*building.xy,building.ground+3.)
            for camera,track in zip(cameras,(street,roof)):
                pan,distance = acoustic_position(camera,impact,source)
                proximity = 1./(1.+distance/190.)
                bandwidth = 1400.+3900.*proximity
                latency = distance/343.
                notch = takes.excerpt('steel',.12+i*.014,.64,.84+i*.019,79.,bandwidth,.025,.24)
                thud = takes.excerpt('concrete',.023,1.27,.66+i*.021,35.,bandwidth,.011,.33)
                roll = takes.excerpt('debris',.12+i*.045,2.71,.71+i*.029,67.,bandwidth,.032,.47)
                place(track,notch,failure+latency,.17*proximity,pan,.19)
                place(track,thud,impact+latency,.49*proximity,pan,.31)
                place(track,roll,impact+latency+.16,.34*proximity,pan,.46)
                place(track,roll,impact+latency+.34,.062*proximity,-pan*.61,.38)
        cut = CUT/FPS
        blend = ramp(t,cut-.065,cut+.14)[:,None]
        master(WAV,t,street*(1.-blend)+roof*blend,STREET_START,1.49,trim_db=2.3)


def encode(finish,ffmpeg):
    finish.audio(ffmpeg)
    temporary = OUTPUT.with_name(OUTPUT.stem+'.encoding.mp4')
    command = [str(ffmpeg),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24',
               '-video_size',f'{SIZE[0]}x{SIZE[1]}','-framerate',str(FPS),'-i','pipe:0','-i',str(WAV),
               '-map','0:v','-map','1:a','-force_key_frames',str((CUT-START)/FPS),*encoder_options(),str(temporary)]
    with subprocess.Popen(command,stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as process:
        try:
            for number in range(START,END):
                process.stdin.write(finish.frame(number).tobytes())
                if (number-START)%48==0:
                    print(f'Composited {number-START+1}/{END-START}',flush=True)
        finally:
            process.stdin.close()
        if process.wait()!=0:
            raise RuntimeError('Could not encode the district collapse film')
    temporary.replace(OUTPUT)
    print(OUTPUT,flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg',type=Path,required=True)
    parser.add_argument('--cached-roof',type=Path,help='Use the matching Cesium camera plates for a missing aftermath tail.')
    args = parser.parse_args()
    encode(DistrictFinish(args.cached_roof),args.ffmpeg)


if __name__=='__main__':
    main()
