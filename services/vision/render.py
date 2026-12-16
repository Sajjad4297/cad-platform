"""Render CAD primitives using title regions only. No detector labels are inputs."""
from math import sin,cos,pi,radians
import re
import cv2
import numpy as np

MEAN=np.array([.485,.456,.406],np.float32)
STD=np.array([.229,.224,.225],np.float32)
SKIP=re.compile(r'^(?:dim.*|txt.*|text.*|ax[eis]*|hid|hatch|fur[n]?.*|grid.*|cadr)$',re.I)

def primitives(doc,region):
    members=set(region["handles"])
    defs={k.casefold():v for k,v in doc["blocks"].items()}
    paths=[]
    def walk(es,tf,stack):
        for e in es:
            if SKIP.match(e["layer"]) or e.get("extrusion",[0,0,1])!=[0,0,1]:
                continue
            kind=e["type"]
            if kind=="INSERT":
                name=e["name"].casefold()
                if name not in defs or name in stack or len(stack)>15 or re.match(r'^(sec[hvl]|nivr|f(e)?lesh|shr-plan)$', name):
                    continue
                block=defs[name]
                a=radians(e.get("rotation",0))
                c,s=cos(a),sin(a)
                x,y=e["insert"][:2]
                u,v=block["base_point"][:2]
                sx,sy=e["xscale"],e["yscale"]
                def local(p):
                    dx,dy=(p[0]-u)*sx,(p[1]-v)*sy
                    return tf([x+c*dx-s*dy,y+s*dx+c*dy])
                walk(block["entities"],local,stack+[name])
                continue
            if kind=="LINE":
                pts=[e["start"],e["end"]]
            elif kind in ("ARC","CIRCLE"):
                x,y=e["center"][:2]
                a=radians(e.get("start_angle",0))
                sweep=(radians(e["end_angle"])-a)%(2*pi) if kind=="ARC" else 2*pi
                pts=[(x+e["radius"]*cos(t),y+e["radius"]*sin(t)) for t in np.linspace(a,a+sweep,60)]
            elif kind in ("LWPOLYLINE","POLYLINE"):
                pts=e["vertices"][:]
                if any(p[-1] for p in pts):continue
                if e["closed"]:pts+=pts[:1]
            else:
                continue
            if len(pts)>1:paths.append(np.array([tf(p) for p in pts]))
    walk([e for e in doc["entities"] if e["handle"] in members],lambda p:p[:2],[])
    return paths


class View:
    def __init__(self,paths):
        coords=np.concatenate(paths)
        self.paths=paths
        lo,hi=coords.min(axis=0),coords.max(axis=0)
        self.center=(lo+hi)/2
        self.k=484/max(hi-lo)
        self.sz=np.round((hi-lo)*self.k+28).astype(int)
    def pixels(self,pts):
        return (np.array(pts)-self.center)*[self.k,-self.k]+255.5
    def render(self,width):
        canvas=np.full((2048,2048),255,np.uint8)
        for path in self.paths:
            pts=np.rint(self.pixels(path)*4+1.5).astype(np.int32)
            cv2.polylines(canvas,[pts],False,0,width,cv2.LINE_AA)
        mono=cv2.resize(canvas,(512,512),interpolation=cv2.INTER_AREA)
        rgb=np.repeat(mono[:,:,None],3,axis=2)
        norm=(rgb.astype(np.float32)/255-MEAN)/STD
        x,y=(512-self.sz)//2
        mask=np.zeros((512,512),bool)
        mask[y:y+self.sz[1],x:x+self.sz[0]]=True
        norm[~mask]=0
        return mono,norm,mask


def clean(paths):
    """Remove disconnected drafting marks outside the largest connected drawing."""
    view=View(paths)
    ink=np.zeros((512,512),np.uint8)
    pixels=[np.rint(view.pixels(p)).astype(np.int32) for p in paths]
    cv2.polylines(ink,pixels,False,255,2)
    _,_,stats,_=cv2.connectedComponentsWithStats(ink)
    x,y,w,h,_=max(stats[1:],key=lambda row:row[4])
    if max(w,h)<300:
        return paths
    return [path for path,points in zip(paths,pixels)
            if any((points[:,0]>=x-3)&(points[:,0]<=x+w+3)&
                   (points[:,1]>=y-3)&(points[:,1]<=y+h+3))]
