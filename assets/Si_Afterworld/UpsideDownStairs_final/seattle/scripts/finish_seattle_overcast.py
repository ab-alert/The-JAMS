"""Composite the Seattle render as a cold, wet industrial ruin."""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from pxr import Usd

from finish_seattle_game_cinematic import (
    Atmosphere, CUT, FPS, FX_SIZE, ROOT, SIZE, SOURCE, STAGE, START,
    export, graphic, gray, noise_stamp, overlay_graphic, smooth, unit,
)


RUNTIME=ROOT/'.local'/'seattle_overcast'
STEM='Seattle_The_Escape_Overcast_Ruins'
W,H=FX_SIZE
RESAMPLE=Image.Resampling.BILINEAR


def film_lut():
    def transfer(r,g,b):
        luma=.2126*r+.7152*g+.0722*b
        # Slate highlights, low-saturation metal, and a charcoal toe.
        value=.80*luma**1.37+.021
        half=smooth(.14,.79,luma)
        tint=tuple(a+b*half for a,b in zip((-.013,.023,.058),(.044,.046,.063)))
        return tuple(unit(value+tone+(c-luma)*.25) for c,tone in zip((r,g,b),tint))
    return ImageFilter.Color3DLUT.generate(33,transfer)


def cloud_field():
    rng=np.random.default_rng(91443)
    density=np.zeros((320,640),np.float32)
    for spacing,weight in ((8,.51),(18,.24),(40,.135),(90,.076),(167,.039)):
        source=Image.fromarray(np.uint8(rng.random((spacing,spacing*2))*255))
        resized=source.resize((640,320),Image.Resampling.BICUBIC)
        density+=np.asarray(resized,dtype=np.float32)*(weight/255.)
    return density


class Overcast:
    def __init__(self, stage_path=STAGE, source=SOURCE, credit_path=None):
        self.source=source
        self.clouds=cloud_field()
        self.grade=film_lut()
        self.atmosphere=Atmosphere(Usd.Stage.Open(str(stage_path)))
        for i in range(len(self.atmosphere.stamps)):
            cloud=noise_stamp(7239+i*19)
            luma=np.asarray(cloud.convert('L'),dtype=np.float32)/255.
            ash=np.stack((.28+.24*luma,.332+.27*luma,.38+.29*luma),axis=-1)
            cool=Image.fromarray(np.uint8(ash*255)).convert('RGBA')
            cool.putalpha(cloud.getchannel('A'))
            self.atmosphere.stamps[i]=cool
        with Image.open(credit_path or source/'map_attribution_overlay.png') as image:
            self.credit=image.convert('RGBA')
        with Image.open(ROOT/'assets'/'seattle'/'Assets'/'weathered_concrete.png') as texture:
            abrasion=texture.convert('L').resize((640,640),Image.Resampling.LANCZOS)
            self.abrasion=np.asarray(abrasion,dtype=np.float32)/255.
        self.title=graphic(77,'THE ESCAPE','SEATTLE CENTER',(86,763))
        self.data=graphic(25,'USGS GROUND MOTION','NISQUALLY 2001    /    STATION 7027',(70,83))
        y,x=np.mgrid[0:1:complex(H),0:1:complex(W)].astype(np.float32)
        self.x=x
        self.y=y
        edges=np.clip(((x-.51)/.78)**2+((y-.51)/.84)**2,0.,1.)
        self.vignette=gray(1.-edges*.235).resize(SIZE,RESAMPLE).convert('RGB')
        self.grains=[Image.effect_noise(SIZE,1.75).convert('RGB') for _ in range(3)]

    def rays(self,frame):
        camera=self.atmosphere.cameras[int(frame>=CUT)]
        mat=np.asarray(camera.GetPrim().GetAttribute('xformOp:transform').Get(frame),dtype=np.float32)
        px=(self.x-.5)*(camera.GetHorizontalApertureAttr().Get(frame)/camera.GetFocalLengthAttr().Get(frame))
        py=(.5-self.y)*(camera.GetVerticalApertureAttr().Get(frame)/camera.GetFocalLengthAttr().Get(frame))
        return mat[3,:3], tuple(px*mat[0,i]+py*mat[1,i]-mat[2,i] for i in range(3))

    def sky_and_wet_road(self,raw,frame):
        light=np.asarray(raw.resize(FX_SIZE,RESAMPLE),dtype=np.float32)/255.
        luma=.2126*light[...,0]+.7152*light[...,1]+.0722*light[...,2]
        soft=np.asarray(gray(luma).filter(ImageFilter.GaussianBlur(2.9)),dtype=np.float32)/255.
        texture=np.asarray(gray(np.abs(luma-soft)).filter(ImageFilter.GaussianBlur(1.4)),dtype=np.float32)/255.
        origin,(rx,ry,rz)=self.rays(frame)
        rad=np.hypot(rx,ry)
        t=frame/FPS
        aerial=frame>=CUT

        longitude=np.arctan2(rx,ry)/(2*math.pi)
        altitude=np.arctan2(rz,rad)/math.pi
        u=(longitude*2.3+.47+t*.0016)%1.
        v=np.clip(.65-altitude*1.67+t*.00034,0.,.999)
        clouds=self.clouds[(v*320).astype(np.int32),(u*640).astype(np.int32)%640]
        sky_value=.80*luma**1.37+.021
        cloud_shade=(.52-clouds)*.52
        sky=np.stack((sky_value+cloud_shade*.88+.035,sky_value+cloud_shade*.96+.087,
                      sky_value+cloud_shade+.143),axis=-1)
        # Only the unobstructed, low-detail sky receives the cloud plate.
        clear=np.clip(1.-texture*7.,0,1.)
        hue=np.clip((light[...,1]-light[...,0]+.028)*23.,.1,1.)
        sky_alpha=(np.clip(rz*17.+.19,0,1)*np.clip((luma-.32)*5.25,0,1)*clear*hue*.73)
        sky_layer=Image.fromarray(np.uint8(np.clip(np.dstack((sky,sky_alpha)),0.,1.)*255))

        haze=(np.exp(-((self.y-.18)/.29)**2)*.18 if aerial else np.exp(-((self.y-.56)/.25)**2)*.103)
        horizon=Image.new('RGBA',FX_SIZE,(92,118,144,0))
        horizon.putalpha(gray(haze*(1.-.47*sky_alpha)))
        sky_layer.alpha_composite(horizon)
        if aerial:
            return sky_layer.resize(SIZE,RESAMPLE)

        # Ray-plane intersection attaches the sheen to the road as the eye moves.
        distance=(origin[2]-16.24)/np.maximum(-rz,.008)
        gx=origin[0]+distance*rx
        gy=origin[1]+distance*ry
        road=np.clip((gx-14.)*.39,0.,1.)*np.clip((46.-gx)*.39,0.,1.)
        road*=np.clip((gy+119.)*.53,0.,1.)*np.clip((-88.2-gy)*.43,0.,1.)
        road*=np.clip(-rz*135.,0.,1.)*np.clip((luma-.235)*3.65,0.,1.)
        road*=np.clip(1.-(light.max(axis=-1)-light.min(axis=-1))*2.85,0.,1.)
        slant=1./(1.+.036*distance**1.55)
        rough_u=np.floor(gx*89.4+gy*11.2).astype(np.int32)%640
        rough_v=np.floor(gy*92.2-gx*9.1).astype(np.int32)%640
        marks=np.clip((.65-self.abrasion[rough_v,rough_u])*2.3,0.,1.)
        wear=Image.new('RGBA',FX_SIZE,(20,32,44,0))
        wear.putalpha(gray(road*marks*(.14+.15*slant)))
        sky_layer.alpha_composite(wear)
        broad=np.sin(gx*1.03+gy*1.38)+np.sin(gx*.63-gy*.57)*.84+np.sin(gx*.35+gy*2.18)*.30
        puddles=np.clip((broad+.63)*.68,0.,1.)
        ripples=.28*np.sin(gx*8.21+gy*17.87+np.sin(gx*1.83+gy*.94)*3.6-t*3.2)
        ripples+=.15*np.sin(gx*4.96+gy*12.1+np.sin(gy*2.76-gx*.44)*1.64+t*3.43)
        glint=np.clip((broad*.40+ripples-.20)*1.65,0.,1.)**2
        by_sky=.82+.18*np.cos(gx*.31+gy*.44)
        spec=np.stack((.48+.25*glint,.61+.20*glint,.725+.195*glint),axis=-1)
        spec_alpha=road*puddles*(.17+.43*glint)*by_sky*(.59+.41*slant)
        gloss=Image.fromarray(np.uint8(np.dstack((spec,spec_alpha))*255))
        sky_layer.alpha_composite(gloss.filter(ImageFilter.GaussianBlur(.5)))
        return sky_layer.resize(SIZE,RESAMPLE)

    def utility_and_lamps(self,frame):
        t=frame/FPS
        project=self.atmosphere.project(frame)
        aerial=frame>=CUT
        plate=Image.new('RGBA',FX_SIZE)
        pen=ImageDraw.Draw(plate)
        lights=Image.new('RGBA',FX_SIZE)
        lamp=ImageDraw.Draw(lights)
        damage=smooth(6.28,9.4,t)
        supports=[((13.5,-93.3,16.45),(12.6,-93.45,24.05)),
                  ((41.7,-93.6,15.9),(41.7+2.8*damage,-93.6-.76*damage,23.58-1.1*damage))]
        if not aerial:
            for foot,top in supports:
                a,b=project(foot),project(top)
                if not a or not b:
                    continue
                thickness=max(2,round(.167*b[2]))
                pen.line((a[0],a[1],b[0],b[1]),fill=(23,29,35,236),width=thickness)
                pen.line((a[0]+thickness*.21,a[1],b[0]+thickness*.21,b[1]),
                         fill=(75,86,96,184),width=max(1,thickness//4))
                tips=[project((top[0]+side*.75,top[1],top[2]-.17)) for side in (-1,1)]
                if all(tips):
                    pen.line((*tips[0][:2],*tips[1][:2]),fill=(29,37,45,233),width=max(1,thickness//2))
            left,right=(pair[1] for pair in supports)
            for side in (0.,.58):
                points=[]
                for i in range(49):
                    f=i/48.
                    point=[a+(b-a)*f for a,b in zip(left,right)]
                    point[1]+=side-.08
                    point[2]-=4*f*(1.-f)*(1.18+damage*.98)+side*.32
                    p=project(point)
                    if p:
                        points.append(p[:2])
                if len(points)>1:
                    pen.line(points,fill=(25,34,44,198),width=1)

        hot=[(16.,-92.3,17.8,0.0),(41.0,-93.4,18.25,0.0),(54.,-83.9,13.8,7.8),
             (-39.,-80.,13.9,9.85),(86.,-84.8,12.5,10.7),(145.,-94.,8.5,12.1),
             (-120.,-84.,10.5,11.1)]
        for i,(x,y,z,on) in enumerate(hot):
            intensity=smooth(on,on+.43,t)
            intensity*=.66+.17*math.sin(t*15.3+i*7.2)+.11*math.sin(t*28.1+i*3.7)
            point=project((x,y,z))
            if not point or intensity<=.03:
                continue
            u,v,scale,_=point
            radius=max(.75,min(4.2,scale*.11))
            lamp.ellipse((u-radius,v-radius,u+radius,v+radius),fill=(255,147,63,round(intensity*250)))
            r=radius*.47
            lamp.ellipse((u-r,v-r,u+r,v+r),fill=(255,218,149,round(intensity*255)))
        plate.alpha_composite(lights.filter(ImageFilter.GaussianBlur(4.2)))
        plate.alpha_composite(lights)
        return plate.resize(SIZE,RESAMPLE)

    def frame(self,number):
        path=self.source/'frames'/f'frame_{number:04d}.png'
        with Image.open(path) as image:
            raw=image.convert('RGB')
        frame=raw.filter(self.grade).convert('RGBA')
        frame.alpha_composite(self.sky_and_wet_road(raw,number))
        frame.alpha_composite(self.utility_and_lamps(number))
        if number/FPS>6.55:
            frame.alpha_composite(self.atmosphere.compose(number))
        rgb=ImageChops.multiply(frame.convert('RGB'),self.vignette)
        frame=ImageChops.add(rgb,self.grains[number%len(self.grains)],offset=-128).convert('RGBA')
        screen=(number-START)/FPS
        if screen<.47:
            frame=Image.blend(frame,Image.new('RGBA',SIZE,(7,13,22,255)),.82*(1.-smooth(.07,.47,screen)))
        overlay_graphic(frame,self.title,smooth(.34,.89,screen)*(1.-smooth(2.62,3.32,screen)))
        overlay_graphic(frame,self.data,smooth(9.50,9.93,screen)*(1.-smooth(11.45,12.10,screen)))
        frame.alpha_composite(self.credit)
        return frame.convert('RGB')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--ffmpeg',type=Path)
    args=parser.parse_args()
    RUNTIME.mkdir(parents=True,exist_ok=True)
    finish=Overcast()
    if args.preview:
        for n in (54,169,194,223,255,305,370):
            finish.frame(n).resize((960,540),Image.Resampling.LANCZOS).save(RUNTIME/f'preview_{n}.png')
        return
    if not args.ffmpeg:
        parser.error('--ffmpeg is required for video export')
    export(finish,args.ffmpeg,STEM,RUNTIME)


if __name__=='__main__':
    main()
