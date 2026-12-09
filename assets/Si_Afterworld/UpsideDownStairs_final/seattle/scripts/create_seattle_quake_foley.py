"""Synthesize the walk and seismic Foley as 48 kHz stereo PCM."""
from array import array
import argparse
import math
from pathlib import Path
import random
import wave

from seattle_quake_motion import FPS, QUAKE_START, motion, smooth


RATE = 48000


def synthesize(target, fracture_time, duration=15., collapses=()):
    states = list(motion())
    _,source,_,strength=states[-1]
    count=round(duration*FPS)
    for f in range(len(states),count):
        t=f/FPS
        states.append((t,source,(0.,0.,0.),strength*math.exp(-(t-15.))))
    states=states[:count]
    samples = len(states)*RATE//FPS
    duration = samples/RATE
    rng = random.Random(1204)
    output = array('h')
    wind = .0
    rumble = .0
    grit = .0
    cracks = [(fracture_time+.10,.54,-.18), (fracture_time+.37,.45,.27),
              (fracture_time+.82,.28,.09), (fracture_time+1.29,.32,-.32),
              (fracture_time+2.06,.31,.50)]
    for at, pan in zip(collapses,(-.56,.43,.07,.66)):
        cracks.extend((at+offset,volume,pan) for offset,volume in ((0.,.92),(.17,.69),(.38,.42),(.65,.30)))
    steps = [(0.43+i/1.75, .13, (i%2-.5)*.65) for i in range(10)]
    steps += [(QUAKE_START+.19,.18,-.25),(QUAKE_START+.61,.14,.29)]
    events=[(round(at*RATE),volume,pan) for at,volume,pan in steps+cracks]
    for f, (t, _, (east,north,up), level) in enumerate(states):
        gain=1.+1.9*(1.-smooth(QUAKE_START,QUAKE_START+.55,t))
        collision = sum(.82*math.exp(-1.65*(t-at))*smooth(at,at+.13,t)
                        for at in collapses if at<=t)
        for i in range(f*RATE//FPS,(f+1)*RATE//FPS):
            seconds = i/RATE
            noise = rng.uniform(-1.,1.)
            wind += .003*(noise-wind)
            rumble += .008*(noise-rumble)
            grit += .11*(noise-grit)
            soft = wind*(.050+.047*smooth(2.7,10.8,t))
            roll = (level+collision)*(rumble*1.35+.047*math.sin(math.tau*(34.*seconds+1.2*math.sin(seconds*1.13))))
            # Opposite signs keep the low frequencies centered and pan the sharper edges.
            left = soft + roll + .00040*up*grit
            right = soft + roll + .00040*north*grit
            for when,volume,pan in events:
                elapsed=(i-when)/RATE
                if 0. <= elapsed < .30:
                    sharp = volume*math.exp(-elapsed*(18. if volume>.25 else 30.))
                    attack = min(1.,elapsed/.004)
                    texture = .52*grit + .30*math.sin(math.tau*(61.*elapsed+2.*elapsed*elapsed))+.15*noise
                    impact = sharp*attack*texture
                    left += impact*(1.-pan)
                    right += impact*(1.+pan)
            fade = min(1.,seconds/.34,(duration-seconds)/.50)
            output.extend((int(32767*math.tanh(left*fade*gain)),int(32767*math.tanh(right*fade*gain))))
    with wave.open(str(target),'wb') as handle:
        handle.setparams((2,2,RATE,samples,'NONE','not compressed'))
        handle.writeframes(output.tobytes())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--fracture-time',type=float,required=True)
    parser.add_argument('--duration',type=float,default=15.)
    parser.add_argument('--collapse-time',type=float,action='append',default=[])
    args=parser.parse_args()
    synthesize(args.output,args.fracture_time,args.duration,args.collapse_time)
