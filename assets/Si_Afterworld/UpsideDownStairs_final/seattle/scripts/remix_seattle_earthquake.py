"""Build natural earthquake Foley for the two Seattle edits and replace their audio tracks."""
import argparse
import math
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np
from pxr import Gf, Usd, UsdGeom

from seattle_quake_motion import FPS, ROOT, motion

ASSETS = ROOT/'assets'/'seattle'
sys.path.insert(0, str(ASSETS))
from escape_audio import SAMPLE_RATE, add_sound, band_noise


RENDERS = ASSETS/'renders'
AUDIO = ASSETS/'audio'
STAGE = ROOT/'Seattle_Cesium_Rooftop_Cinematic.usda'
LENGTH = 18.
ROOF_START = 4.
STREET_START = 1.
CUT = 9.5


def ramp(time, start, end):
    x=np.clip((time-start)/(end-start),0.,1.)
    return x*x*(3.-2.*x)


def acoustic_position(camera, time, point):
    pose=camera.GetPrim().GetAttribute('xformOp:transform').Get(time*FPS)
    local=pose.GetInverse().Transform(Gf.Vec3d(*point))
    distance=local.GetLength()
    pan=np.clip(local[0]/max(distance,1.)*.83,-.7,.7)
    return float(pan),distance


def concrete_voice(rng, length, mass, distant=False):
    n=round(length*SAMPLE_RATE)
    t=np.arange(n)/SAMPLE_RATE
    # Two cascades model the impact of a slab and the later scattering of aggregate.
    attack=1.-np.exp(-t/(.025 if distant else .013))
    thud=band_noise(rng,n,23,142)*attack*np.exp(-t/(.25+mass*.27))
    grind=band_noise(rng,n,122,680 if distant else 1050)
    grind*=ramp(t,.031,.16)*np.exp(-t/(.41+mass*.30))
    grit=band_noise(rng,n,580,1590 if distant else 4960)
    grit*=ramp(t,.037,.12)*np.exp(-t/(.20+mass*.20))
    irregular=band_noise(rng,n,.95,13.)
    grit*=np.clip(.63+.31*irregular,.20,1.2)
    tail=band_noise(rng,n,180,580 if distant else 1600)
    tail*=ramp(t,.21,.62)*np.exp(-t/(.58+mass*.32))
    return (.65*thud+.34*grind+(.062 if distant else .19)*grit+.080*tail)*ramp(length-t,0.,.13)


def brittle_crack(rng,n,sharpness):
    t=np.arange(n)/SAMPLE_RATE
    taper=ramp(t,0.,.0014)*(1.-ramp(t,.62*t[-1],t[-1]))
    bass=band_noise(rng,n,63,415)*np.exp(-t/rng.uniform(.013,.027))
    upper=band_noise(rng,n,720,5200)*np.exp(-t/rng.uniform(.008,.021))
    return taper*(bass*.69+upper*sharpness)


def metal_strain(rng, seconds):
    n=round(seconds*SAMPLE_RATE)
    t=np.arange(n)/SAMPLE_RATE
    # Modulated, noisy friction with brief resonances from buckling members.
    base=band_noise(rng,n,141.,970.)
    squeal=band_noise(rng,n,654.,2410.)
    friction=np.clip(.58+.22*band_noise(rng,n,3.1,18.),.13,1.2)
    phase=2*math.pi*t*(74.+24*np.exp(-t/.39)+9*np.sin(5.1*t))
    voice=base*.70+squeal*.23+np.sin(phase)*.09
    return voice*friction*ramp(t,0.,.09)*(1.-ramp(t,seconds*.47,seconds))


def scatter(rng, direct, distant, start, point, intensity, cameras, span):
    pan_near,distance_near=acoustic_position(cameras[0],start,point)
    pan_far,distance_far=acoustic_position(cameras[1],start,point)
    for _ in range(int(38+40*intensity)):
        delay=rng.uniform(0.,span)**1.18
        gain=rng.uniform(.006,.043)*intensity*math.exp(-delay/(span*.68))
        n=int(rng.choice((2048,4096,6144)))
        chip=brittle_crack(rng,n,rng.uniform(.28,.45))
        place=rng.uniform(-.29,.29)
        add_sound(direct,chip,start+delay+min(.12,distance_near/343.),gain,pan_near+place)
        # Fine rattles wash together at the rooftop's listening distance.
        if rng.random()<.63:
            add_sound(distant,chip,start+delay+min(.36,distance_far/343.),gain*.25,pan_far+place*.6)


def mix_stage():
    rng=np.random.default_rng(702755)
    count=round(LENGTH*SAMPLE_RATE)
    t=np.arange(count,dtype=np.float64)/SAMPLE_RATE
    near=np.zeros((count,2),dtype=np.float64)
    roof=np.zeros_like(near)
    stage=Usd.Stage.Open(str(STAGE))
    cameras=[UsdGeom.Camera.Get(stage,path) for path in (
        '/SeattleQuake/Cameras/WalkerEyes',stage.GetRootLayer().customLayerData['preferredCamera'])]

    states=list(motion())
    seismic=np.interp(t,[row[0] for row in states],[row[3] for row in states])
    seismic*=np.exp(-np.maximum(0.,t-states[-1][0])*1.44)
    # Let motion from the recorded earthquake control the rising, uneven rumble.
    undertow=band_noise(rng,count,20.,55.)
    earth=band_noise(rng,count,43.,154.)
    structures=band_noise(rng,count,127.,416.)
    mottling=np.clip(.72+.28*band_noise(rng,count,1.4,13.),.27,1.25)
    roll=(undertow*.044+earth*.061+structures*.024)*seismic*mottling
    near+=roll[:,None]*.87
    roof+=roll[:,None]*.80

    # Shared distant ambience and decorrelated gusts surround the listener.
    diffuse=band_noise(rng,count,103.,355.)
    for ch in (0,1):
        gust=np.clip(.83+.25*band_noise(rng,count,.33,2.54),.36,1.38)
        wind=band_noise(rng,count,44.,374.)
        air=band_noise(rng,count,420.,1780.)
        near[:,ch]+=diffuse*.0042+gust*(wind*.0060+air*.0032)
        roof[:,ch]+=diffuse*.0059+gust*(wind*.0098+air*.0041)
    residual=band_noise(rng,count,510.,2120.)*seismic*.0062
    near+=residual[:,None]
    roof+=residual[:,None]*.61

    footfalls=(.38,.95,1.50,2.10,2.65,3.21,3.78,4.37,4.92,5.48,5.99,6.31,8.31,8.72)
    for i,start in enumerate(footfalls):
        n=12288
        elapsed=np.arange(n)/SAMPLE_RATE
        step=band_noise(rng,n,64.,236.)*np.exp(-elapsed/.029)
        scuff=band_noise(rng,n,376.,3760.)*ramp(elapsed,.023,.052)*np.exp(-elapsed/.037)
        sound=(step*.69+scuff*.24)*ramp(elapsed,0.,.009)
        pan=(-1)**i*.13
        add_sound(near,sound,start,.062 if start<5.72 else .091,pan)
        add_sound(near,sound,start+.138,.0069,-pan)

    breaks=((5.91,(24,-96,16),.57),(6.35,(27,-84,16),.91),
            (6.65,(35,-77,17),1.10),(6.93,(52,-77,14),.85),
            (7.29,(12,-79,12),.80),(7.83,(-22,-68,14),.76),
            (8.42,(89,-80,16),.95),(9.67,(-69,-65,11),.78),
            (10.40,(121,-86,9),.77),(11.20,(158,-95,10),.81))
    for onset,point,amount in breaks:
        pan,_=acoustic_position(cameras[0],onset,point)
        wide,_=acoustic_position(cameras[1],onset,point)
        body=concrete_voice(rng,.64,.25)
        add_sound(near,body,onset,.10*amount,pan)
        add_sound(roof,body,onset+.32,.028*amount,wide)
        for tap in (.0,.045,.126):
            burst=brittle_crack(rng,8192,rng.uniform(.48,.71))
            add_sound(near,burst,onset+tap,.065*amount,pan)
            add_sound(roof,burst,onset+tap+.28,.021*amount,wide)

    # Collapse timings follow the animated building contacts on the shared USD timeline.
    buildings=((6.57,8.23,(64,-61,15),1.18),
               (9.48,10.94,(-23,-68,15),1.0),
               (10.71,12.19,(120,-81,11),1.08),
               (11.81,13.32,(179,-97,10),.91))
    for release,contact,point,weight in buildings:
        pan_near,dist_near=acoustic_position(cameras[0],contact,point)
        pan_roof,dist_roof=acoustic_position(cameras[1],contact,point)
        groan=metal_strain(rng,1.4)
        add_sound(near,groan,release+.10,.037*weight,pan_near)
        add_sound(roof,groan,release+.36,.016*weight,pan_roof)
        for offset,power in ((0.,1.),(.17,.68),(.41,.54),(.72,.28)):
            contact_voice=concrete_voice(rng,1.66,weight)
            wide_voice=concrete_voice(rng,2.24,weight,True)
            arrival=min(.15,dist_near/343.)
            distant_arrival=min(.82,dist_roof/343.)
            add_sound(near,contact_voice,contact+arrival+offset,.142*power*weight,pan_near)
            add_sound(roof,wide_voice,contact+distant_arrival+offset,.119*power*weight,pan_roof)
            if offset==0.:
                antiphon=.12+rng.uniform(0.,.04)
                add_sound(near,contact_voice,contact+arrival+antiphon,.038*weight,-pan_near*.68)
                add_sound(roof,wide_voice,contact+distant_arrival+.226,.032*weight,-pan_roof*.68)
        scatter(rng,near,roof,contact-.12,point,weight,cameras,1.89)
    return t,near,roof


def write_audio(path, t, sound, start, gain_db):
    count=int(start*SAMPLE_RATE)
    window=t[count:]-start
    sound=sound[count:].copy()
    # Gentle saturation contains peak transients while keeping quieter wind audible.
    sound=np.tanh(sound*1.56)*.865
    fade=ramp(window,0.,.072)*ramp(window[-1]-window,0.,.43)
    sound*=10**(gain_db/20)*fade[:,None]
    pcm=np.rint(np.clip(sound,-.96,.96)*32767.).astype('<i2')
    with wave.open(str(path),'wb') as output:
        output.setparams((2,2,SAMPLE_RATE,len(pcm),'NONE','not compressed'))
        output.writeframes(pcm.tobytes())


def replace_audio(ffmpeg, picture, sound, target):
    preflight=target.with_name(target.stem+'.encoding.mp4')
    subprocess.run([str(ffmpeg),'-v','error','-y','-i',str(picture),'-i',str(sound),
                    '-map','0:v:0','-map','1:a:0','-map_metadata','0','-c:v','copy',
                    '-c:a','aac','-b:a','256k','-ar',str(SAMPLE_RATE),'-movflags','+faststart',str(preflight)],
                   check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    preflight.replace(target)
    print(target,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg',type=Path,required=True)
    args=parser.parse_args()
    AUDIO.mkdir(parents=True,exist_ok=True)
    t,near,roof=mix_stage()
    cut=ramp(t,CUT-.045,CUT+.10)[:,None]
    edits=(('Rooftop_Cinematic',roof,ROOF_START,5.3),
           ('Street_to_Rooftop',near*(1.-cut)+roof*cut,STREET_START,3.5))
    for name,sound,start,gain_db in edits:
        foley=AUDIO/f'Seattle_{name}_Earthquake_Foley.wav'
        write_audio(foley,t,sound,start,gain_db)
        source=RENDERS/f'Seattle_The_Escape_{name}_1080p.mp4'
        output=RENDERS/f'Seattle_The_Escape_{name}_Earthquake_Audio_1080p.mp4'
        replace_audio(args.ffmpeg,source,foley,output)


if __name__=='__main__':
    main()
