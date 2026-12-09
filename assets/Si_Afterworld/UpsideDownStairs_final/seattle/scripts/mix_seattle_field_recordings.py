"""Mix recorded construction debris, metal and weather for both Seattle cuts."""
import argparse
import math
from pathlib import Path
import subprocess
import wave

import numpy as np
from pxr import Usd, UsdGeom

from remix_seattle_earthquake import (
    AUDIO, CUT, LENGTH, RENDERS, ROOF_START, SAMPLE_RATE, STAGE, STREET_START,
    acoustic_position, add_sound, band_noise, motion, ramp, replace_audio,
)


RECORDINGS = AUDIO/'field_recordings'


class Takes:
    def __init__(self, ffmpeg):
        self.audio={}
        for name in ('boots','concrete','debris','steel','thunder'):
            path=RECORDINGS/f'{name}.mp3'
            result=subprocess.run([str(ffmpeg),'-v','error','-i',str(path),'-vn','-ac','2',
                                   '-ar',str(SAMPLE_RATE),'-c:a','pcm_f32le','-f','f32le','pipe:1'],
                                  check=True,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.audio[name]=np.frombuffer(result.stdout,dtype='<f4').reshape(-1,2)

    def excerpt(self,name,source,start_length,speed,lo,hi,fade_in=.013,fade_out=.16):
        n=round(start_length*SAMPLE_RATE)
        i=round(source*SAMPLE_RATE)
        samples=self.audio[name][i:i+math.ceil(n*speed)+2]
        if len(samples)<math.ceil(n*speed)+1:
            raise ValueError(f'Excerpt runs past the end of {name}.')
        position=np.arange(n)*speed
        row=np.arange(len(samples))
        audio=np.stack([np.interp(position,row,samples[:,c]) for c in (0,1)],axis=-1)
        f=np.maximum(np.fft.rfftfreq(n,1./SAMPLE_RATE),.01)
        spectral=1./np.sqrt((1.+(lo/f)**6)*(1.+(f/hi)**6))
        audio=np.fft.irfft(np.fft.rfft(audio,axis=0)*spectral[:,None],n=n,axis=0)
        t=np.arange(n)/SAMPLE_RATE
        window=ramp(t,0.,fade_in)*ramp(start_length-t,0.,fade_out)
        return audio*window[:,None]


def place(track, sound, start, level, pan=0., spread=.25):
    # The recordings retain their short natural reflections and some stereo width.
    s=sound/(max(np.max(np.abs(sound)),.001))
    middle=s.mean(axis=1)
    add_sound(track,middle,start,level,pan)
    sides=(s[:,0]-s[:,1])*.5*level*spread
    i=round(start*SAMPLE_RATE)
    n=min(len(sides),len(track)-i)
    if n>0:
        track[i:i+n,0]+=sides[:n]
        track[i:i+n,1]-=sides[:n]


def ground_roll(takes, t, shake, near, roof):
    # Use the low part of a real rolling recording as acoustic material.
    # Nisqually station data shapes its intensity over the scene timeline.
    n=len(t)
    mix=np.zeros_like(near)
    for at,source,length,speed,gain,pan in ((5.50,44.05,12.55,.84,.257,-.055),
                                           (9.78,78.58,8.20,.93,.173,.14)):
        record=takes.excerpt('thunder',source,length,speed,23.,181.,1.01,1.6)
        place(mix,record,at,gain,pan,.46)
    pulse=ramp(t,5.53,5.96)*(1.-ramp(t,14.14,17.54))
    response=pulse*(.42+.63*shake)
    near+=mix*response[:,None]
    roof+=mix*response[:,None]*.87

    # Subtle residual vibration under the real-world layers connects separate impacts.
    rng=np.random.default_rng(48115)
    body=band_noise(rng,n,33.,137.)*shake
    near+=body[:,None]*.020
    roof+=body[:,None]*.018
    city=band_noise(rng,n,118.,460.)
    for channel in (0,1):
        gust=np.clip(.74+.31*band_noise(rng,n,.52,2.7),.22,1.4)
        air=band_noise(rng,n,228.,1460.)
        wind=band_noise(rng,n,48.,390.)
        near[:,channel]+=.0037*city+.0061*gust*wind+.0026*gust*air
        roof[:,channel]+=.0052*city+.011*gust*wind+.0040*gust*air


def shoes(takes, near):
    # Hand-picked heel strikes from a single outdoor asphalt walk.
    contacts=(.83,1.39,1.95,2.61,3.67,4.21,4.79,5.31,7.59,9.45,12.91)
    picture=(.38,.95,1.50,2.10,2.65,3.21,3.78,4.37,4.92,5.48,5.99,6.31,8.31,8.72)
    for i,step in enumerate(picture):
        sample=contacts[i%len(contacts)]
        speed=(.94,1.04,1.01,1.08)[i%4]
        hit=takes.excerpt('boots',sample-.104,.37,speed,53.,4800.,.023,.12)
        pan=(-1)**i*.13
        level=(.057 if step<5.72 else .076)*(1.-.09*(i%3))
        place(near,hit,step-.104/speed,level,pan,.24)


def structures(takes, cameras, near, roof):
    simple=((6.10,(24,-96,16),.42),(6.46,(27,-84,16),.67),
            (6.74,(35,-77,17),.85),(7.06,(52,-77,14),.72),
            (7.53,(12,-79,12),.48),(8.58,(92,-78,13),.61),
            (9.73,(-69,-65,11),.57),(10.56,(121,-86,9),.47))
    for i,(onset,point,force) in enumerate(simple):
        close,d1=acoustic_position(cameras[0],onset,point)
        far,d2=acoustic_position(cameras[1],onset,point)
        clip='debris' if i in (2,4,6) else 'concrete'
        offset=(.59 if i in (2,4,6) else .021)
        speed=(1.17,.96,1.08)[i%3]
        gravel=takes.excerpt(clip,offset,.64,speed,76.,5100.,.008,.26)
        dull=takes.excerpt(clip,offset,.80,.82,51.,1510.,.017,.31)
        place(near,gravel,onset+min(.18,d1/343.),.142*force,close,.30)
        place(roof,dull,onset+min(.69,d2/343.),.067*force,far,.36)

    towers=((6.62,8.23,(64,-61,15),1.05,4.00,.79),
            (9.52,10.94,(-23,-68,15),.88,5.64,.91),
            (10.76,12.19,(120,-81,11),1.0,3.62,.66),
            (11.87,13.32,(179,-97,10),.90,6.27,.85))
    for i,(release,land,point,size,metal_in,speed) in enumerate(towers):
        close,d1=acoustic_position(cameras[0],land,point)
        far,d2=acoustic_position(cameras[1],land,point)
        near_delay=min(.16,d1/343.)
        roof_delay=min(.81,d2/343.)
        strain=takes.excerpt('steel',metal_in,2.05,speed,109.,2300.,.17,.46)
        strain_far=takes.excerpt('steel',metal_in,2.21,speed*.95,91.,1200.,.24,.62)
        place(near,strain,release+near_delay,.096*size,close,.33)
        place(roof,strain_far,release+roof_delay,.061*size,far,.27)

        # The major fall is a close crack, a heavy drop, then the recording's separate impacts.
        close_hit=takes.excerpt('concrete',.019,1.24,.76+i*.042,33.,3650.,.009,.23)
        far_hit=takes.excerpt('concrete',.014,1.46,.63+i*.038,28.,1110.,.023,.32)
        falling=takes.excerpt('debris',.039+i*.054,3.46,.92+i*.055,47.,5650.,.025,.47)
        falling_far=takes.excerpt('debris',.026+i*.089,3.38,.77+i*.047,46.,1780.,.029,.54)
        place(near,close_hit,land+near_delay,.388*size,close,.24)
        place(near,falling,land+near_delay+.13,.336*size,close,.42)
        place(roof,far_hit,land+roof_delay,.294*size,far,.34)
        place(roof,falling_far,land+roof_delay+.16,.255*size,far,.47)
        reflections=(.106,.218) if i%2==0 else (.129,.249)
        for j,echo in enumerate(reflections):
            place(near,falling,land+near_delay+echo,.058*size/(j+1),-close*.62,.12)
            place(roof,falling_far,land+roof_delay+echo+.073,.047*size/(j+1),-far*.55,.28)


def master(path, t, full, start, gain, trim_db=3.6):
    i=round(start*SAMPLE_RATE)
    signal=full[i:].copy()
    clip_time=t[i:]-start
    fade=ramp(clip_time,0.,.10)*ramp(clip_time[-1]-clip_time,0.,.53)
    signal=np.tanh(signal*gain)*.915*fade[:,None]*10**(trim_db/20.)
    pcm=np.rint(np.clip(signal,-.98,.98)*32767.).astype('<i2')
    with wave.open(str(path),'wb') as file:
        file.setparams((2,2,SAMPLE_RATE,len(pcm),'NONE','not compressed'))
        file.writeframes(pcm.tobytes())
    print(f'{path.name}: {len(pcm)/SAMPLE_RATE:.2f} seconds',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg',type=Path,required=True)
    args=parser.parse_args()
    takes=Takes(args.ffmpeg)
    stage=Usd.Stage.Open(str(STAGE))
    cameras=[UsdGeom.Camera.Get(stage,path) for path in (
        '/SeattleQuake/Cameras/WalkerEyes',stage.GetRootLayer().customLayerData['preferredCamera'])]
    count=round(LENGTH*SAMPLE_RATE)
    t=np.arange(count,dtype=np.float64)/SAMPLE_RATE
    states=list(motion())
    shake=np.interp(t,[row[0] for row in states],[row[3] for row in states])
    shake*=np.exp(-np.maximum(0.,t-states[-1][0])*1.44)
    near=np.zeros((count,2),dtype=np.float64)
    roof=np.zeros_like(near)
    ground_roll(takes,t,shake,near,roof)
    shoes(takes,near)
    structures(takes,cameras,near,roof)
    blend=ramp(t,CUT-.065,CUT+.14)[:,None]
    deliverables=(('Rooftop_Cinematic',ROOF_START,roof,1.78),
                  ('Street_to_Rooftop',STREET_START,near*(1.-blend)+roof*blend,1.54))
    for name,start,full,gain in deliverables:
        path=AUDIO/f'Seattle_{name}_Field_Earthquake.wav'
        master(path,t,full,start,gain)
        video=RENDERS/f'Seattle_The_Escape_{name}_1080p.mp4'
        result=RENDERS/f'Seattle_The_Escape_{name}_Field_Earthquake_1080p.mp4'
        replace_audio(args.ffmpeg,video,path,result)


if __name__=='__main__':
    main()
