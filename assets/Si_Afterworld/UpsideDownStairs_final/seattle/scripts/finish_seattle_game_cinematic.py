"""Finish the Seattle Center cut with projected dust, film color and an original score."""
import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import random
import subprocess
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from pxr import Gf, Usd, UsdGeom

from seattle_quake_motion import ROOT, FPS, smooth


SOURCE = ROOT/'.local'/'cesium_collapse_export'
RUNTIME = ROOT/'.local'/'seattle_game_cinematic'
RENDERS = ROOT/'assets'/'seattle'/'renders'
STAGE = ROOT/'Seattle_Cesium_Collapse.usda'
SIZE = (1920,1080)
FX_SIZE = (960,540)
START, CUT, END = 24, 228, 432
STEM = 'Seattle_The_Escape_Game_Cinematic'
SAMPLE_RATE = 48000


def unit(x):
    return max(0.,min(1.,x))


def gray(values):
    return Image.fromarray(np.uint8(np.clip(values,0.,1.)*255))


def make_tables():
    def lut(r,g,b):
        luma=.2126*r+.7152*g+.0722*b
        shadow=(1.-smooth(.13,.66,luma))*.87
        hi=smooth(.29,.91,luma)
        # The same colors stay identifiable during the transition into dusk.
        return tuple(unit((unit((c-.032)*1.08)**(1.20-.09*warm))*.94+.023
                          + shadow*cool_tint + hi*warm_tint)
                     for c,cool_tint,warm_tint in zip((r,g,b),
                          (-.030-.022*dusk,.023+.012*dusk,.039+.038*dusk),
                          (.054+.026*warm,.017-.005*dusk,-.037-.011*warm)))
    result=[]
    for i in range(11):
        dusk=i/10
        warm=1.-dusk*.65
        result.append(ImageFilter.Color3DLUT.generate(33,lut))
    return result


def noise_stamp(seed):
    """Generate a feathered fractal density field with interior billows."""
    rng=np.random.default_rng(seed)
    res=144
    y,x=np.mgrid[-1:1:complex(res),-1:1:complex(res)]
    layers=np.zeros((res,res), dtype=np.float32)
    for spacing,blend in ((6,.57),(13,.26),(30,.12),(57,.05)):
        data=np.uint8(rng.random((spacing,spacing))*255)
        upsized=Image.fromarray(data).resize((res,res),Image.Resampling.BICUBIC)
        layers+=np.asarray(upsized,dtype=np.float32)*(blend/255.)
    distance=np.sqrt(x*x+(y*1.04)**2)
    contour=np.clip((.92-distance+(layers-.52)*.71)*2.55,0.,1.)
    density=contour**1.6*np.clip((layers-.21)*1.72,.12,1.)
    rgb=np.stack((.44+.38*layers,.35+.34*layers,.26+.31*layers,density),axis=-1)
    return Image.fromarray(np.uint8(np.clip(rgb,0,1)*255))


@dataclass(frozen=True)
class Puff:
    position: tuple
    velocity: tuple
    birth: float
    life: float
    radius: float
    strength: float
    stamp: int
    angle: float


class Atmosphere:
    def __init__(self,stage):
        self.stage=stage
        layer=stage.GetRootLayer().customLayerData
        self.cameras=[UsdGeom.Camera.Get(stage,layer[key]) for key in ('preferredCamera','overviewCamera')]
        self.stamps=[noise_stamp(7239+i*19) for i in range(9)]
        self.dust=[]
        self.sparks=[]
        rng=random.Random(6162)
        # Points are in the same Seattle-local coordinates as the collapse meshes.
        clouds=[(-17,-73,4,9.98,13.),(16,-72,4,7.07,8.),(57,-82,5,7.72,14.),
                (80,-73,3,8.74,15.),(115,-84,3,11.32,17.),(173,-95,4,12.58,15.),
                (-98,-63,3,9.65,12.),(-135,-76,2,10.90,13.),(205,-103,4,13.3,13.)]
        for x,y,z,t,radius in clouds:
            for i in range(8):
                self.dust.append(Puff((x+rng.uniform(-6,6),y+rng.uniform(-9,9),z+rng.uniform(-2,8)),
                                      (rng.uniform(1.4,5.1),rng.uniform(-2.4,.4),rng.uniform(1.5,4.8)),
                                      t+rng.uniform(-.25,1.55),rng.uniform(3.9,8.4),radius*rng.uniform(.69,1.26),
                                      rng.uniform(.26,.45),rng.randrange(len(self.stamps)),rng.uniform(-18.,18.)))
        hits=[(57,-82,18.,7.72),(27,-83,18.,7.11),(46,-93,31.,7.96),(-23,-68,16.,10.87),
              (124,-83,21.,12.15),(172,-90,15.,13.29)]
        for x,y,z,t in hits:
            for _ in range(26):
                self.sparks.append(((x+rng.uniform(-5.,5.),y+rng.uniform(-4.,4.),z+rng.uniform(0.,5.)),
                                    (rng.uniform(-17.,17.),rng.uniform(-16.,13.),rng.uniform(6.,22.)),
                                    t+rng.uniform(-.14,.49),rng.uniform(.32,.82),rng.uniform(.65,1.55)))

    def project(self,frame):
        camera=self.cameras[int(frame>=CUT)]
        matrix=camera.GetPrim().GetAttribute('xformOp:transform').Get(frame).GetInverse()
        focal=camera.GetFocalLengthAttr().Get(frame)
        cx=FX_SIZE[0]/2
        cy=FX_SIZE[1]/2
        fx=FX_SIZE[0]*focal/camera.GetHorizontalApertureAttr().Get(frame)
        fy=FX_SIZE[1]*focal/camera.GetVerticalApertureAttr().Get(frame)

        def project(position):
            px,py,pz=matrix.Transform(Gf.Vec3d(*position))
            depth=-pz
            if depth<2.7:
                return None
            return cx+fx*px/depth,cy-fy*py/depth,fx/depth,depth

        return project

    def compose(self,frame):
        t=frame/FPS
        project=self.project(frame)
        plate=Image.new('RGBA',FX_SIZE)
        visible=[]
        for puff in self.dust:
            age=t-puff.birth
            if age<=0. or age>=puff.life:
                continue
            position=tuple(p+v*age for p,v in zip(puff.position,puff.velocity))
            sample=project(position)
            if sample is None:
                continue
            x,y,scale,z=sample
            bounds=min(690.,scale*puff.radius*(.52+.33*math.sqrt(age)))
            if bounds<2. or x+bounds<0. or y+bounds<0. or x-bounds>FX_SIZE[0] or y-bounds>FX_SIZE[1]:
                continue
            opacity=puff.strength*smooth(0.,.82,age)*(1.-smooth(2.6,puff.life,age))
            opacity*=smooth(4.5,14.,z)
            if opacity>.012:
                visible.append((z,x,y,bounds,opacity,puff))
        for _,x,y,radius,alpha,puff in sorted(visible,key=lambda item:-item[0]):
            sprite=self.stamps[puff.stamp]
            variant=sprite.resize((max(4,round(2*radius)),max(4,round(radius*1.29))),Image.Resampling.BILINEAR)
            tilt=puff.angle+math.sin((t-puff.birth)*.87)*7.
            variant=variant.rotate(tilt,Image.Resampling.BILINEAR,expand=True)
            variant.putalpha(variant.getchannel('A').point(lambda v: round(v*alpha*1.23)))
            plate.alpha_composite(variant,(round(x-variant.width*.5),round(y-variant.height*.52)))

        sparks=Image.new('RGBA',FX_SIZE)
        marks=ImageDraw.Draw(sparks)
        for initial,velocity,birth,life,size in self.sparks:
            age=t-birth
            if age<=0. or age>=life:
                continue
            def point(sec):
                return project((initial[0]+velocity[0]*sec,initial[1]+velocity[1]*sec,
                                initial[2]+velocity[2]*sec-10.4*sec*sec))
            current=point(age)
            past=point(max(0.,age-.041))
            if current is None or past is None:
                continue
            x,y,scale,_=current
            qx,qy= past[:2]
            if not (-28<x<FX_SIZE[0]+28 and -28<y<FX_SIZE[1]+28):
                continue
            alpha=round(210*(1.-age/life)**.59)
            thickness=max(1,min(3,round(size*scale*.15)))
            marks.line((qx,qy,x,y),fill=(255,153,56,alpha),width=thickness)
            marks.ellipse((x-.75,y-.75,x+.75,y+.75),fill=(255,230,159,alpha))
        plate.alpha_composite(sparks.filter(ImageFilter.GaussianBlur(2.2)))
        plate.alpha_composite(sparks)
        return plate.resize(SIZE,Image.Resampling.BILINEAR)


def tracked(draw, xy, value, font, color, gap):
    x,y=xy
    for letter in value:
        draw.text((round(x),y),letter,font=font,fill=color)
        x+=draw.textlength(letter,font=font)+gap


def graphic(size,text,sub,position):
    fonts=Path('C:/Windows/Fonts')
    display=ImageFont.truetype(str(fonts/'bahnschrift.ttf'),size)
    label=ImageFont.truetype(str(fonts/'segoeui.ttf'),23 if size>60 else 20)
    layer=Image.new('RGBA',SIZE)
    draw=ImageDraw.Draw(layer)
    x,y=position
    tracked(draw,(x,y),text,display,(241,245,240,255),.155*size)
    if sub:
        tracked(draw,(x+4,y+size+24),sub,label,(240,187,126,255),3.3)
    shadow=Image.new('RGBA',SIZE,(3,12,19,0))
    shadow.putalpha(layer.getchannel('A').filter(ImageFilter.GaussianBlur(10.5)))
    shadow.alpha_composite(layer)
    return shadow,shadow.getbbox()


def overlay_graphic(image,graphic,alpha):
    if alpha<=0.:
        return
    overlay,bounds=graphic
    section=overlay.crop(bounds)
    section.putalpha(section.getchannel('A').point(lambda v:round(v*alpha)))
    image.alpha_composite(section,bounds[:2])


class Finish:
    def __init__(self):
        self.tables=make_tables()
        self.sky_field=self.light_fields()
        self.atmosphere=Atmosphere(Usd.Stage.Open(str(STAGE)))
        with Image.open(SOURCE/'map_attribution_overlay.png') as credit:
            self.credit=credit.convert('RGBA')
        self.title=graphic(94,'THE ESCAPE','SEATTLE CENTER', (91,735))
        self.data=graphic(25,'USGS GROUND MOTION','NISQUALLY 2001    /    STATION 7027',(74,85))

    @staticmethod
    def light_fields():
        y,x=np.mgrid[0:1:complex(270),0:1:complex(480)]
        outer=np.clip(((x-.49)/.79)**2+((y-.47)/.87)**2,0,1)
        beam=np.exp(-(((x-.10)+y*.44)/.42)**2-(y/.89)**2)
        low=np.exp(-((y-.77)/.238)**2)*(.42+.58*np.sin(np.pi*x)**2)
        grain=[Image.effect_noise(SIZE,2.0).convert('RGB') for _ in range(5)]
        masks=[gray(1.-factor*outer).resize(SIZE,Image.Resampling.BILINEAR).convert('RGB')
               for factor in (.16,.245)]
        warms=[gray(beam*weight).resize(SIZE,Image.Resampling.BILINEAR) for weight in (.105,.135)]
        fog=gray(.074*low).resize(SIZE,Image.Resampling.BILINEAR)
        return grain,masks,warms,fog

    def frame(self,number):
        with Image.open(SOURCE/'frames'/f'frame_{number:04d}.png') as raw:
            scene=raw.convert('RGB')
        t=number/FPS
        screen=(number-START)/FPS
        dusk=smooth(2.8,11.3,t)
        air=number>=CUT
        grains,masks,warms,fog=self.sky_field
        grade=scene.filter(self.tables[round(dusk*10)])
        # Directional glow is drawn only from actual highlights in the city plate.
        left=grade.resize((480,270),Image.Resampling.BILINEAR).convert('L')
        highlights=left.point(lambda v: max(0, min(255,round((v-165)*.88))))
        spread=highlights.filter(ImageFilter.GaussianBlur(7.0)).resize(SIZE,Image.Resampling.BILINEAR)
        amber=Image.new('RGB',SIZE,(255,196,125) if not air else (247,198,150))
        glow=ImageChops.multiply(spread,warms[int(air)]).point(lambda v: min(255,v*3))
        grade=Image.composite(amber,grade,glow)
        if air:
            grade=Image.composite(Image.new('RGB',SIZE,(165,152,128)),grade,fog)
        grade=ImageChops.multiply(grade,masks[int(air)])
        grade=ImageChops.add(grade,grains[number%len(grains)],offset=-128)
        grade=grade.convert('RGBA')
        if t>6.55:
            grade.alpha_composite(self.atmosphere.compose(number))
        transition=1.-smooth(.18,.57,screen)
        if transition:
            grade=Image.blend(grade,Image.new('RGBA',SIZE,(5,12,17,255)),transition*.75)
        overlay_graphic(grade,self.title,smooth(.31,.83,screen)*(1.-smooth(2.75,3.42,screen)))
        overlay_graphic(grade,self.data,smooth(9.05,9.63,screen)*(1.-smooth(11.91,12.60,screen)))
        grade.alpha_composite(self.credit)
        return grade.convert('RGB')


def synthesize(path):
    with wave.open(str(SOURCE/'quake_foley.wav'),'rb') as recording:
        assert (recording.getframerate(),recording.getnchannels(),recording.getsampwidth())==(SAMPLE_RATE,2,2)
        recording.setpos(START*SAMPLE_RATE//FPS)
        pcm=recording.readframes((END-START)*SAMPLE_RATE//FPS)
    base=np.frombuffer(pcm,dtype='<i2').reshape(-1,2).astype(np.float64)/32768.
    t=np.arange(len(base),dtype=np.float64)/SAMPLE_RATE
    length=len(t)/SAMPLE_RATE
    tau=math.tau
    def curve(a,b):
        q=np.clip((t-a)/(b-a),0.,1.)
        return q*q*(3.-2.*q)
    swell=curve(.15,4.)*(1.-.33*curve(11.,16.2))
    drone=(np.sin(tau*36.708*t)+.27*np.sin(tau*73.416*t+.6*np.sin(tau*.41*t)))*.039*swell
    depth=(curve(2.9,6.1)-.55*curve(9.4,16.3))
    harmony=sum(.008*np.sin(tau*hz*t+phase+.38*np.sin(tau*.37*t+phase))
                for hz,phase in ((73.416,.0),(110.,.7),(146.83,1.),(174.614,1.7),(220.,.8)))
    bed=.75*depth*harmony+drone
    rng=np.random.default_rng(478)
    textured_noise=rng.normal(0.,1.,len(t))
    for center,intensity in ((4.78,.12),(6.62,.16),(7.30,.22),(8.49,.19),
                             (9.93,.16),(11.24,.15),(12.36,.18)):
        elapsed=np.maximum(0.,t-center)
        envelope=(t>=center)*np.minimum(1.,elapsed/.010)*np.exp(-elapsed*6.7)
        chirp=31.*elapsed+2.1*(1.-np.exp(-18.*elapsed))
        bed+=intensity*envelope*(.89*np.sin(tau*chirp)+.13*textured_noise)
    for clock in np.arange(.60,8.42,.51):
        delta=np.maximum(0.,t-clock)
        envelope=(t>=clock)*np.minimum(1.,delta/.027)*np.exp(-delta*13.)
        bed+=.026*envelope*(np.sin(tau*48.*delta)+.25*np.sin(tau*96.*delta))
    pad=.016*curve(7.9,10.5)*(1.-curve(13.6,16.9))*np.sin(tau*(220.*t+.16*np.sin(tau*.21*t)))
    audio=base*1.63+np.stack((bed+pad,bed+np.roll(pad,103)),axis=-1)
    fade=curve(0.,.088)*(1.-curve(length-.53,length-.002))
    audio=np.tanh(audio*1.14)*fade[:,None]
    with wave.open(str(path),'wb') as handle:
        handle.setparams((2,2,SAMPLE_RATE,len(t),'NONE','not compressed'))
        handle.writeframes((audio*32767).astype('<i2').tobytes())


def encoder_options(rate='22M'):
    return ['-c:v','h264_nvenc','-preset','p5','-profile:v','high','-b:v',rate,
            '-maxrate','32M','-bufsize','44M','-pix_fmt','yuv420p',
            '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
            '-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart']


def export(finish,ffmpeg,stem=STEM,runtime=RUNTIME):
    mix=runtime/'cinematic_mix.wav'
    synthesize(mix)
    output=RENDERS/(stem+'_1080p.mp4')
    temporary=output.with_name(output.stem+'.encoding.mp4')
    ff=str(ffmpeg)
    command=[ff,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24',
             '-video_size','1920x1080','-framerate',str(FPS),'-i','pipe:0','-i',str(mix),
             '-map','0:v','-map','1:a','-force_key_frames',str((CUT-START)/FPS),
             *encoder_options(),str(temporary)]
    with subprocess.Popen(command,stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as process:
        try:
            for number in range(START,END):
                process.stdin.write(finish.frame(number).tobytes())
                if (number-START)%24==0:
                    print(f'Composited {number-START+1}/{END-START}',flush=True)
        finally:
            process.stdin.close()
        if process.wait()!=0:
            raise RuntimeError('FFmpeg could not encode the cinematic.')
    temporary.replace(output)
    print(output,flush=True)
    half=(CUT-START)/FPS
    for suffix,begin in (('First_Person',0.),('Aerial',half)):
        angle=RENDERS/(f'{stem}_{suffix}_1080p.mp4')
        temp=angle.with_name(angle.stem+'.encoding.mp4')
        subprocess.run([ff,'-v','error','-y','-ss',str(begin),'-i',str(output),'-t',str(half),
                        '-map','0:v','-map','0:a','-c:v','copy','-frames:v',str(CUT-START),
                        '-af',f'afade=t=in:d=0.11,afade=t=out:st={half-.18}:d=0.18',
                        '-c:a','aac','-b:a','256k','-movflags','+faststart',str(temp)],
                       check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        temp.replace(angle)
        print(angle,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--ffmpeg',type=Path)
    args=parser.parse_args()
    RUNTIME.mkdir(parents=True,exist_ok=True)
    finish=Finish()
    if args.preview:
        for number in (54,169,194,223,255,305,370):
            finish.frame(number).resize((960,540),Image.Resampling.LANCZOS).save(RUNTIME/f'preview_{number}.png')
        return
    if args.ffmpeg is None:
        parser.error('--ffmpeg is required for video export')
    export(finish,args.ffmpeg)


if __name__=='__main__':
    main()
