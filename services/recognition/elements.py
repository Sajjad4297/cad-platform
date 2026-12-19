"""Geometric candidates in native drawing coordinates. No nominal size assumptions."""
from collections import defaultdict
from math import atan2, cos, sin, pi, radians, dist, degrees
from statistics import median
import re
from structure import circulation, normalize

def dot(p,q):
    return p[0]*q[0]+p[1]*q[1]


def make(kind, handles, p, q, thickness, tests, **extra):
    return dict(kind=kind,handles=handles,start=list(p),end=list(q),
                span=dist(p,q),thickness=thickness,evidence=tests,decision="pending",**extra)


def doorway(block):
    """Require a real radial leaf and fit the opening to two matching jambs."""
    items=block["entities"]
    arcs=[e for e in items if e["type"]=="ARC"]
    if not 1<=len(arcs)<=2:
        return
    lines=[(e["start"][:2],e["end"][:2]) for e in items if e["type"]=="LINE"]
    boxes=[]
    for e in items:
        if e["type"]!="LWPOLYLINE" or not e.get("closed") or any(v[-1] for v in e["vertices"]):
            continue
        pts={(round(x,5),round(y,5)) for x,y,*_ in e["vertices"]}
        if len(pts)==4 and len({x for x,y in pts})==len({y for x,y in pts})==2:
            boxes.append(tuple(zip(*pts)))
    if len(boxes)!=2:
        return
    a,b=boxes
    axis=max((0,1),key=lambda i:abs(sum(a[i])-sum(b[i])))
    normal=1-axis
    lo=min(a[axis]+b[axis])
    hi=max(a[axis]+b[axis])
    span=hi-lo
    depth=max(a[normal]+b[normal])-min(a[normal]+b[normal])
    if not 0<depth<span*.4:
        return
    for i in (axis,normal):
        if abs((max(a[i])-min(a[i]))-(max(b[i])-min(b[i])))>depth*.05:
            return
    if abs(min(a[normal])-min(b[normal]))>depth*.05:
        return
    leaves=[]
    for arc in arcs:
        r=arc["radius"]
        center=arc["center"][:2]
        sweep=(arc["end_angle"]-arc["start_angle"])%360
        if not (20<=sweep<=150 and r>0 and
                any(min(dist(center,pt) for pt in zip(*box))<depth*.1 for box in boxes)):
            return
        def radial(u,v):
            theta=degrees(atan2(v[1]-center[1],v[0]-center[0]))
            relative=(theta-arc["start_angle"]+2)%360-2
            return (dist(center,u)<r*.04 and abs(dist(center,v)-r)<r*.04
                    and -2<=relative<=sweep+2)
        if not any(radial(p,q) or radial(q,p) for p,q in lines):
            return
        leaves.append((center,r,arc["start_angle"],sweep))
    clear=span-sum(max(box[axis])-min(box[axis]) for box in boxes)
    if abs(sum(a[1] for a in leaves)-clear)>span*.06:
        return
    mid=(max(a[normal])+min(a[normal]))/2
    return ((lo,mid),(hi,mid),depth,leaves) if axis==0 else ((mid,lo),(mid,hi),depth,leaves)


def door(e,block,pattern,transform=None,handle=None,scale_mag=None):
    if (not pattern or e.get("extrusion",[0,0,1])!=[0,0,1] or
        e.get("row_count",1)!=1 or e.get("column_count",1)!=1):
        return
    a,b,depth,leaves=pattern
    sx,sy=e.get("xscale",1),e.get("yscale",1)
    if not sx or abs(abs(sx)-abs(sy))>1e-6:
        return
    t=radians(e.get("rotation",0))
    def local(p):
        x=(p[0]-block["base_point"][0])*sx
        y=(p[1]-block["base_point"][1])*sy
        pt=(e["insert"][0]+cos(t)*x-sin(t)*y,e["insert"][1]+sin(t)*x+cos(t)*y)
        return transform(*pt) if transform else pt
    eff_scale=abs(sx)*(scale_mag if scale_mag is not None else 1.0)
    swings=[]
    for center,r,start,sweep in leaves:
        swings.append([local(center)]+[local((center[0]+r*cos(radians(start+sweep*j/20)),
                                              center[1]+r*sin(radians(start+sweep*j/20)))) for j in range(21)]+[local(center)])
    return make("door",[handle or e["handle"]],local(a),local(b),depth*eff_scale,
                ["paired_jambs","radial_leaf","swing_fits_opening"],block=e["name"],swings=swings)


def column_box(block):
    """Detect a structural column block: one closed 4-vertex rectangle, no arcs or text."""
    items=block["entities"]
    if not items or len(items)>12:
        return
    if any(e["type"] in ("ARC","TEXT","MTEXT","DIMENSION","INSERT") for e in items):
        return
    boxes=[]
    for e in items:
        if e["type"]!="LWPOLYLINE" or not e.get("closed") or any(v[-1] for v in e["vertices"]):
            continue
        pts={(round(x,5),round(y,5)) for x,y,*_ in e["vertices"]}
        if len(pts)==4 and len({x for x,y in pts})==len({y for x,y in pts})==2:
            xs,ys=zip(*pts)
            w,h=max(xs)-min(xs),max(ys)-min(ys)
            if w>0 and h>0 and .25<=w/h<=4:
                boxes.append((min(xs),min(ys),max(xs),max(ys),w,h))
    if len(boxes)!=1:
        return
    x0,y0,x1,y1,w,h=boxes[0]
    if w>=h:
        return ((x0,(y0+y1)/2),(x1,(y0+y1)/2),((x0+x1)/2,y0),((x0+x1)/2,y1))
    return (((x0+x1)/2,y0),((x0+x1)/2,y1),(x0,(y0+y1)/2),(x1,(y0+y1)/2))


def bulge_arc(a,b,bulge):
    """Convert a bulged LWPOLYLINE segment (a->b, bulge=tan(sweep/4)) to (center, radius, start_deg, end_deg)."""
    dx,dy=b[0]-a[0],b[1]-a[1]
    chord=dist(a,b)
    if chord<1e-7 or not bulge:
        return None
    sweep=4*atan2(bulge,1)
    r=abs(chord/(2*sin(sweep/2)))
    if r<=0:
        return None
    h=(r*r-(chord/2)**2)**.5 if r*r>(chord/2)**2 else 0.0
    sign=1 if bulge>0 else -1
    if abs(bulge)>1:
        sign=-sign
    mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
    nx,ny=-dy/chord,dx/chord
    cx,cy=mx+sign*h*nx,my+sign*h*ny
    sa=degrees(atan2(a[1]-cy,a[0]-cx))%360
    ea=degrees(atan2(b[1]-cy,b[0]-cx))%360
    if bulge<0:
        sa,ea=ea,sa
    return ((cx,cy),r,sa,ea)


def expand(items,defs,patterns,col_patterns):
    """Recursively expand nested blocks into world doors, column candidates, edges, and arcs."""
    doors,raw_edges,raw_columns,raw_arcs=[],[],[],[]
    visited=0

    def walk(entities,transform,parent,stack,root_handle,scale_mag):
        nonlocal visited
        for e in entities:
            visited+=1
            if visited>100000 or len(stack)>32:
                return
            raw_layer=e.get("layer","0")
            layer=parent if raw_layer=="0" else raw_layer
            hnd=root_handle or e.get("handle")
            if e.get("extrusion",[0,0,1])!=[0,0,1]:
                continue
            if e["type"]=="INSERT":
                key=e["name"].casefold()
                block=defs.get(key)
                if not block or not block["entities"] or key in stack:
                    continue
                if e.get("row_count",1)!=1 or e.get("column_count",1)!=1:
                    continue
                bx,by,bz=block["base_point"]
                x,y,z=e["insert"]
                if bz or z:
                    continue
                if key not in patterns:
                    patterns[key]=doorway(block)
                if patterns[key]:
                    if scale_mag is not None:
                        obj=door(e,block,patterns[key],transform,hnd,scale_mag)
                        if obj and not any(dist(obj["start"],d["start"])<1e-5 and dist(obj["end"],d["end"])<1e-5 for d in doors):
                            doors.append(obj)
                    continue
                sx,sy=e.get("xscale",1),e.get("yscale",1)
                if not sx or not sy:
                    continue
                t=radians(e.get("rotation",0))
                c,s=cos(t),sin(t)
                def local(u,v,bx=bx,by=by,x=x,y=y,c=c,s=s,sx=sx,sy=sy,tf=transform):
                    dx,dy=(u-bx)*sx,(v-by)*sy
                    return tf(x+c*dx-s*dy,y+s*dx+c*dy)
                if key not in col_patterns:
                    col_patterns[key]=column_box(block)
                if col_patterns[key]:
                    p1,p2,q1,q2=col_patterns[key]
                    a,b=local(*p1),local(*p2)
                    t1,t2=local(*q1),local(*q2)
                    span,thick=dist(a,b),dist(t1,t2)
                    if thick>span:
                        a,b,span,thick=t1,t2,thick,span
                    if span>0 and thick>0:
                        raw_columns.append(dict(handles=[hnd],start=list(a),end=list(b),
                                                span=span,thickness=thick,layer=layer,block=e["name"]))
                    continue
                next_scale=(scale_mag*abs(sx)) if (scale_mag is not None and abs(abs(sx)-abs(sy))<=1e-6) else None
                walk(block["entities"],local,layer,stack+[key],hnd,next_scale)
                continue
            if re.search(r"dim|text|axis|grid|furn|stair|پله|hatch|مبلمان|اندازه",layer,re.I) or layer.casefold() in ("hid","ax"):
                continue
            if e["type"]=="ARC" and scale_mag is not None:
                c0=e["center"][:2]
                r0=e["radius"]
                if r0>0 and not e["center"][2]:
                    wc=transform(*c0)
                    p_s=transform(c0[0]+r0*cos(radians(e["start_angle"])),c0[1]+r0*sin(radians(e["start_angle"])))
                    p_m=transform(c0[0]+r0*cos(radians(e["start_angle"]+((e["end_angle"]-e["start_angle"])%360)/2)),
                                  c0[1]+r0*sin(radians(e["start_angle"]+((e["end_angle"]-e["start_angle"])%360)/2)))
                    p_e=transform(c0[0]+r0*cos(radians(e["end_angle"])),c0[1]+r0*sin(radians(e["end_angle"])))
                    sa=degrees(atan2(p_s[1]-wc[1],p_s[0]-wc[0]))%360
                    ma=degrees(atan2(p_m[1]-wc[1],p_m[0]-wc[0]))%360
                    ea=degrees(atan2(p_e[1]-wc[1],p_e[0]-wc[0]))%360
                    if ((ma-sa)%360)>((ea-sa)%360):
                        sa,ea=ea,sa
                    raw_arcs.append((wc,r0*scale_mag,sa,ea,hnd,layer))
                continue
            if e["type"]=="LWPOLYLINE" and not e.get("elevation") and scale_mag is not None:
                pts=e["vertices"]
                for a,b in zip(pts,pts[1:]+(pts[:1] if e["closed"] else [])):
                    if a[-1]:
                        arc_info=bulge_arc(transform(*a[:2]),transform(*b[:2]),a[-1])
                        if arc_info:
                            raw_arcs.append((*arc_info,hnd,layer))
            for a,b in edges(e):
                ta,tb=transform(*a),transform(*b)
                if dist(ta,tb)>=1e-7:
                    raw_edges.append((ta,tb,hnd,layer))

    walk(items,lambda x,y:(x,y),"0",[],None,1.0)
    return doors,raw_edges,raw_columns,raw_arcs


def edges(e):
    if e.get("extrusion",[0,0,1])!=[0,0,1]:
        return
    if e["type"]=="LINE":
        if not e["start"][2] and not e["end"][2]:
            yield e["start"][:2],e["end"][:2]
    if e["type"]=="LWPOLYLINE" and not e.get("elevation"):
        pts=e["vertices"]
        for a,b in zip(pts,pts[1:]+(pts[:1] if e["closed"] else [])):
            if not a[-1]:
                yield a[:2],b[:2]


def seg_dist(p,a,b):
    vx,vy=b[0]-a[0],b[1]-a[1]
    l2=vx*vx+vy*vy
    if l2<=0:
        return dist(p,a)
    t=max(0.0,min(1.0,((p[0]-a[0])*vx+(p[1]-a[1])*vy)/l2))
    return dist(p,(a[0]+t*vx,a[1]+t*vy))


def walls(raw_edges,doors,raw_columns=()):
    # Projection gives the actual shared run, including for diagonal wall edges.
    base=median(d["thickness"] for d in doors) if doors else None
    groups=defaultdict(list)
    seen=set()
    for a,b,handle,layer in raw_edges:
        if dist(a,b)<1e-7:
            continue
        angle=round(degrees(atan2(b[1]-a[1],b[0]-a[0])),2)%180
        u=(cos(radians(angle)),sin(radians(angle)))
        v=(-u[1],u[0])
        l,h=sorted([dot(a,u),dot(b,u)])
        offset=(dot(a,v)+dot(b,v))/2
        key=(angle,round(offset,5),round(l,5),round(h,5))
        if key not in seen:
            groups[angle].append((offset,l,h,handle,layer))
            seen.add(key)
    candidates=[]
    short_candidates=[]
    limited=False
    for angle,rows in groups.items():
        rows.sort()
        c,s=cos(radians(angle)),sin(radians(angle))
        def point(x,y):
            return [c*x-s*y,s*x+c*y]
        for i,(y,a,b,handle,layer) in enumerate(rows):
            explicit=bool(re.search(r"wall|دیوار",layer,re.I))
            for j in range(i+1,min(len(rows),i+100)):
                z,l,h,other,layer2=rows[j]
                gap=z-y
                if base and gap>base*2.1:
                    break
                if not base and gap>(b-a)/.7:
                    break
                if gap<1e-6 or layer!=layer2:
                    continue
                lo,hi=max(a,l),min(b,h)
                if hi-lo<gap*.7 or hi-lo<min(b-a,h-l)*.72:
                    continue
                if base and min(abs(gap/base-k) for k in (1,2))>.08:
                    continue
                if any(y+gap*.05<yy<z-gap*.05 and min(hi,hh)-max(lo,ll)>.5*(hi-lo)
                       for yy,ll,hh,_,_ in rows[i+1:j]):
                    continue
                if not base and not explicit:
                    continue
                mid=(y+z)/2
                tests=["parallel_overlap","jamb_depth_pattern" if base else "wall_layer"]
                w=make("wall",[handle,other],point(lo,mid),point(hi,mid),gap,tests,layer=layer)
                if hi-lo>=gap*2:
                    candidates.append(w)
                elif base or explicit:
                    short_candidates.append(w)
            else:
                if i+100<len(rows):
                    limited=True
    # Windows need three aligned rails (exact or mitered ends) plus wall hosts on both sides.
    all_walls=candidates+short_candidates
    windows=[]
    rail_edges=set()
    for angle,rows in groups.items():
        c,s=cos(radians(angle)),sin(radians(angle))
        by_layer=defaultdict(list)
        for row in rows:
            by_layer[row[4]].append(row)
        for layer,lrows in by_layer.items():
            win_layer=bool(re.search(r"win|پنجره|glass|شیشه",layer,re.I))
            if len(lrows)<(2 if win_layer else 3):
                continue
            for i,(y,a1,b1,h1,_) in enumerate(lrows):
                if h1 in rail_edges:
                    continue
                for k in range(i+(1 if win_layer else 2),min(len(lrows),i+40)):
                    z,a3,b3,h3,_=lrows[k]
                    depth=z-y
                    if base and depth>base*2.2:
                        break
                    if depth<=1e-6 or h3 in rail_edges:
                        continue
                    if max(abs(a1-a3),abs(b1-b3))>depth*1.1:
                        continue
                    inner=[lrows[m] for m in range(i+1,k) if lrows[m][3] not in rail_edges
                           and max(abs(a1-lrows[m][1]),abs(a3-lrows[m][1]),abs(b1-lrows[m][2]),abs(b3-lrows[m][2]))<=depth*1.1]
                    mid_row=next((r for r in inner if abs((z+y)/2-r[0])<=depth*.12),None)
                    quad=None
                    if not mid_row and len(inner)>=2:
                        for p_i in range(len(inner)):
                            for p_j in range(p_i+1,len(inner)):
                                m1,m2=inner[p_i],inner[p_j]
                                if abs((m1[0]+m2[0])/2-(z+y)/2)<=depth*.12 and 0<m2[0]-m1[0]<=depth*.6:
                                    quad=(m1,m2)
                                    break
                            if quad:
                                break
                    if mid_row:
                        mid,a2,b2,h2=mid_row[0],mid_row[1],mid_row[2],mid_row[3]
                        win_handles,ev=[h1,h2,h3],["three_rails","wall_both_sides"]
                    elif quad:
                        m1,m2=quad
                        mid,a2,b2=(m1[0]+m2[0])/2,(m1[1]+m2[1])/2,(m1[2]+m2[2])/2
                        win_handles,ev=[h1,m1[3],m2[3],h3],["four_rails","wall_both_sides"]
                    elif win_layer and not inner:
                        mid,a2,b2=(y+z)/2,(a1+a3)/2,(b1+b3)/2
                        win_handles,ev=[h1,h3],["two_rails","window_layer","wall_both_sides"]
                    else:
                        continue
                    if b2-a2<depth*2.5 or min(b1,b2,b3)-max(a1,a2,a3)<depth*2.5:
                        continue
                    p,q=[c*a2-s*mid,s*a2+c*mid],[c*b2-s*mid,s*b2+c*mid]
                    hosts=[]
                    for endpoint in (p,q):
                        def matches(w):
                            tol=max(w["thickness"],depth)*.65
                            if seg_dist(endpoint,w["start"],w["end"])>tol:
                                return False
                            wx,wy=w["end"][0]-w["start"][0],w["end"][1]-w["start"][1]
                            collinear=w["span"]>0 and abs(dot((wx,wy),(-s,c)))<.15*w["span"]
                            return (abs(w["thickness"]-depth)<=max(w["thickness"],depth)*.12) if collinear else True
                        host=next((w for w in all_walls if matches(w)),None)
                        if host:
                            hosts.append(host)
                    if len(hosts)==2 and hosts[0]!=hosts[1]:
                        rail_edges.update(win_handles)
                        windows.append(make("window",win_handles,p,q,depth,ev,layer=layer))
                        break
    # Retain short wall piers only when anchored to a full wall, door, or confirmed window.
    anchors=[w for w in candidates if not rail_edges.intersection(w["handles"])]+doors+windows
    kept_short=[]
    for sw in short_candidates:
        if rail_edges.intersection(sw["handles"]):
            continue
        if any(min(seg_dist(pt,a["start"],a["end"]) for pt in (sw["start"],sw["end"]))<=max(sw["thickness"],a["thickness"])*.65 for a in anchors):
            sw["evidence"].append("anchored_pier")
            kept_short.append(sw)
    final_walls=[w for w in candidates if not rail_edges.intersection(w["handles"])]+kept_short
    # Stitch collinear wall runs across small (<=1.25*thickness) inner-face notches when a face edge is continuous.
    stitched=[]
    wall_groups=defaultdict(list)
    for w in final_walls:
        a,b=w["start"],w["end"]
        angle=round(degrees(atan2(b[1]-a[1],b[0]-a[0])),2)%180
        u=(cos(radians(angle)),sin(radians(angle)))
        v=(-u[1],u[0])
        l,h=sorted([dot(a,u),dot(b,u)])
        mid=(dot(a,v)+dot(b,v))/2
        wall_groups[(angle,w["layer"])].append([mid,l,h,w])
    openings=doors+windows
    for (angle,layer),wlist in wall_groups.items():
        c,s=cos(radians(angle)),sin(radians(angle))
        wlist.sort(key=lambda r:(round(r[0],2),r[1]))
        raw_edges=groups[angle]
        merged=[]
        for mid,l,h,w in wlist:
            if merged:
                pm,pl,ph,pw=merged[-1]
                t=max(w["thickness"],pw["thickness"])
                gap_len=l-ph
                if (abs(mid-pm)<=t*.08 and abs(w["thickness"]-pw["thickness"])<=t*.08
                    and 0<gap_len<=t*1.25):
                    g_mid=[c*(ph+l)/2-s*pm,s*(ph+l)/2+c*pm]
                    has_opening=any(seg_dist(g_mid,o["start"],o["end"])<t*.6 for o in openings)
                    shared_face=bool(set(w["handles"]).intersection(pw["handles"]))
                    if not shared_face:
                        for ey,el,eh,_,elay in raw_edges:
                            if elay==layer and el<=ph+1e-3 and eh>=l-1e-3 and min(abs(ey-(pm-t/2)),abs(ey-(pm+t/2)))<=t*.08:
                                shared_face=True
                                break
                    if shared_face and not has_opening:
                        new_h=max(ph,h)
                        pw["start"]=[c*pl-s*pm,s*pl+c*pm]
                        pw["end"]=[c*new_h-s*pm,s*new_h+c*pm]
                        pw["span"]=new_h-pl
                        pw["handles"]=sorted(set(pw["handles"]+w["handles"]))
                        if "continuous_face_bridge" not in pw["evidence"]:
                            pw["evidence"].append("continuous_face_bridge")
                        merged[-1][2]=new_h
                        continue
            merged.append([mid,l,h,w])
        stitched.extend(r[3] for r in merged)
    # Extend a collinear wall/pier to meet a hosted window if one of its face edges already reaches the window.
    edge_by_handle=defaultdict(list)
    for angle,rows in groups.items():
        c,s=cos(radians(angle)),sin(radians(angle))
        for y,l,h,handle,_ in rows:
            edge_by_handle[handle].append((angle,y,l,h))
    for w in stitched:
        a,b=w["start"],w["end"]
        angle=round(degrees(atan2(b[1]-a[1],b[0]-a[0])),2)%180
        c,s=cos(radians(angle)),sin(radians(angle))
        u,v=(c,s),(-s,c)
        l,h=sorted([dot(a,u),dot(b,u)])
        mid=(dot(a,v)+dot(b,v))/2
        t=w["thickness"]
        face_spans=[(el,eh) for hnd in w["handles"] for ea,ey,el,eh in edge_by_handle[hnd] if ea==angle]
        if not face_spans:
            continue
        f_lo,f_hi=min(x[0] for x in face_spans),max(x[1] for x in face_spans)
        for win in windows:
            wa,wb=win["start"],win["end"]
            w_ang=round(degrees(atan2(wb[1]-wa[1],wb[0]-wa[0])),2)%180
            if w_ang!=angle:
                continue
            w_mid=(dot(wa,v)+dot(wb,v))/2
            if abs(w_mid-mid)>t*.12:
                continue
            wl,wh=sorted([dot(wa,u),dot(wb,u)])
            if 0<l-wh<=t*.65 and f_lo<=wh+1e-3:
                l=wh
            elif 0<wl-h<=t*.65 and f_hi>=wl-1e-3:
                h=wl
            else:
                continue
            w["start"]=[c*l-s*mid,s*l+c*mid]
            w["end"]=[c*h-s*mid,s*h+c*mid]
            w["span"]=h-l
            if "continuous_face_bridge" not in w["evidence"]:
                w["evidence"].append("continuous_face_bridge")
    # Controlled cross-layer wall pairing: only unused handles, strict thickness match, and anchored to the wall network.
    used_handles={h for o in windows+stitched for h in o["handles"]}
    net_anchors=stitched+doors+windows
    cross_walls=[]
    for angle,rows in groups.items():
        c,s=cos(radians(angle)),sin(radians(angle))
        for i,(y,a,b,h1,lay1) in enumerate(rows):
            if h1 in used_handles:
                continue
            exp1=bool(re.search(r"wall|دیوار",lay1,re.I))
            for j in range(i+1,min(len(rows),i+100)):
                z,l,h,h2,lay2=rows[j]
                gap=z-y
                if base and gap>base*2.1:
                    break
                if not base and gap*2>b-a:
                    break
                if gap<1e-6 or lay1==lay2 or h2 in used_handles:
                    continue
                exp2=bool(re.search(r"wall|دیوار",lay2,re.I))
                if not base and not (exp1 and exp2):
                    continue
                if base and min(abs(gap/base-k) for k in (1,2))>.05:
                    continue
                lo,hi=max(a,l),min(b,h)
                if hi-lo<gap*2 or hi-lo<min(b-a,h-l)*.85:
                    continue
                if any(y+gap*.05<yy<z-gap*.05 and min(hi,hh)-max(lo,ll)>.5*(hi-lo)
                       for yy,ll,hh,_,_ in rows[i+1:j]):
                    continue
                mid=(y+z)/2
                p,q=[c*lo-s*mid,s*lo+c*mid],[c*hi-s*mid,s*hi+c*mid]
                if net_anchors and not any(min(seg_dist(pt,an["start"],an["end"]) for pt in (p,q))<=max(gap,an["thickness"])*.65 for an in net_anchors):
                    continue
                if not net_anchors and not (exp1 and exp2):
                    continue
                cw=make("wall",[h1,h2],p,q,gap,["parallel_overlap","cross_layer_pair"],layer=lay1)
                cross_walls.append(cw)
                used_handles.update((h1,h2))
    stitched.extend(cross_walls)
    # Retain structural column blocks anchored to the wall/opening network so column corners seal cleanly.
    ref_thick=base or (median(w["thickness"] for w in stitched) if stitched else None)
    col_anchors=stitched+doors+windows
    if ref_thick and col_anchors:
        for col in raw_columns:
            if not (ref_thick*.8<=min(col["span"],col["thickness"]) and max(col["span"],col["thickness"])<=ref_thick*5):
                continue
            mid=[(col["start"][0]+col["end"][0])/2,(col["start"][1]+col["end"][1])/2]
            if any(min(seg_dist(pt,an["start"],an["end"]) for pt in (col["start"],col["end"],mid))<=max(col["thickness"],an["thickness"])*.65 for an in col_anchors):
                stitched.append(make("column",col["handles"],col["start"],col["end"],col["thickness"],
                                     ["structural_column"],layer=col["layer"],block=col["block"]))
    return windows+stitched,limited


def curved_walls(raw_arcs,base):
    """Detect concentric arc pairs (curved walls) and discretize centerlines into chords."""
    out=[]
    used=set()
    for i,(c1,r1,s1,e1,h1,lay1) in enumerate(raw_arcs):
        if i in used:
            continue
        exp1=bool(re.search(r"wall|دیوار",lay1,re.I))
        for j in range(i+1,len(raw_arcs)):
            if j in used:
                continue
            c2,r2,s2,e2,h2,lay2=raw_arcs[j]
            if lay1!=lay2:
                continue
            gap=abs(r2-r1)
            if gap<=1e-6 or dist(c1,c2)>gap*.08:
                continue
            if base and min(abs(gap/base-k) for k in (1,2))>.08:
                continue
            if not base and not exp1:
                continue
            sw1=(e1-s1)%360
            sw2=(e2-s2)%360
            # Find angular overlap relative to s1.
            o2_s=(s2-s1)%360
            o2_e=o2_s+sw2
            lo,hi=max(0.0,o2_s),min(sw1,o2_e)
            if hi-lo<10:
                lo,hi=max(0.0,o2_s-360),min(sw1,o2_e-360)
            if hi-lo<10:
                continue
            rm=(r1+r2)/2
            cx,cy=(c1[0]+c2[0])/2,(c1[1]+c2[1])/2
            steps=max(1,int((hi-lo)/15)+1)
            pts=[(cx+rm*cos(radians(s1+lo+(hi-lo)*k/steps)),
                  cy+rm*sin(radians(s1+lo+(hi-lo)*k/steps))) for k in range(steps+1)]
            for a,b in zip(pts,pts[1:]):
                out.append(make("wall",[h1,h2],a,b,gap,["concentric_arcs"],layer=lay1))
            used.update((i,j))
            break
    return out


def loose_doors(raw_arcs,raw_edges,wall_runs,existing_doors,base):
    """Detect unframed/model-space swing doors (arc + radial leaf) anchored to walls on both sides."""
    found=[]
    wall_only=[w for w in wall_runs if w["kind"]=="wall"]
    if not wall_only:
        return found
    ref_t=base or median(w["thickness"] for w in wall_only)
    for center,r,sa,ea,ah,layer in raw_arcs:
        sweep=(ea-sa)%360
        if not (30<=sweep<=120 and r>=ref_t*2.5):
            continue
        p_sa=(center[0]+r*cos(radians(sa)),center[1]+r*sin(radians(sa)))
        p_ea=(center[0]+r*cos(radians(ea)),center[1]+r*sin(radians(ea)))
        leaf_at=None
        leaf_h=None
        for a,b,eh,_ in raw_edges:
            for u,v in ((a,b),(b,a)):
                if dist(center,u)<r*.04 and abs(dist(center,v)-r)<r*.04:
                    if dist(v,p_sa)<r*.06:
                        leaf_at="sa"; leaf_h=eh; break
                    if dist(v,p_ea)<r*.06:
                        leaf_at="ea"; leaf_h=eh; break
            if leaf_at:
                break
        if not leaf_at:
            continue
        strike=p_ea if leaf_at=="sa" else p_sa
        if any(min(dist(center,d["start"]),dist(center,d["end"]))<r*.2 and min(dist(strike,d["start"]),dist(strike,d["end"]))<r*.2
               for d in existing_doors+found):
            continue
        h_host=next((w for w in wall_only if seg_dist(center,w["start"],w["end"])<=max(w["thickness"],ref_t)*.85),None)
        s_host=next((w for w in wall_only if w is not h_host and seg_dist(strike,w["start"],w["end"])<=max(w["thickness"],ref_t)*.85),None)
        if not (h_host and s_host):
            continue
        thick=min(h_host["thickness"],s_host["thickness"])
        swing=[center]+[(center[0]+r*cos(radians(sa+sweep*j/20)),center[1]+r*sin(radians(sa+sweep*j/20))) for j in range(21)]+[center]
        found.append(make("door",[ah,leaf_h],center,strike,thick,
                          ["loose_swing_arc","radial_leaf","wall_contact"],layer=layer,swings=[swing]))
    return found


def detect(cad,regions):
    defs={k.casefold():v for k,v in cad["blocks"].items()}
    entities={e["handle"]:e for e in cad["entities"]}
    patterns={}
    col_patterns={}
    for region in regions:
        if (region.get("review") or {}).get("kind",region["kind"]) not in ("plan","unknown"):
            continue
        items=[entities[h] for h in region["handles"] if h in entities]
        doors,raw_edges,raw_columns,raw_arcs=expand(items,defs,patterns,col_patterns)
        runs,limited=walls(raw_edges,doors,raw_columns)
        base=median(d["thickness"] for d in doors) if doors else None
        runs.extend(curved_walls(raw_arcs,base))
        runs=normalize(runs)
        doors.extend(loose_doors(raw_arcs,raw_edges,runs,doors,base))
        # A wall is a supported overlapping run, not the full length of either edge.
        stair_edges = raw_edges + [(a,b,e["handle"],e["layer"]) for e in items
            if re.search("stair|پله",e.get("layer",""),re.I) for a,b in edges(e)]
        region["elements"]=doors+runs+circulation(stair_edges,items,runs)
        region["search_limited"]=limited
        for col in runs:
            if col["kind"] == "column":
                a,b = complex(*col["start"]),complex(*col["end"])
                offset = (b-a)*.5j*col["thickness"]/col["span"]
                pts = [[z.real,z.imag] for z in (a-offset,b-offset,b+offset,a+offset,a-offset)]
                col["rings"] = [pts]
                xs,ys = zip(*pts)
                col["bounds"] = [min(xs),min(ys),max(xs),max(ys)]
        for i,obj in enumerate(region["elements"]):
            obj["id"]=region["id"]+"-"+str(i+1)
        for obj in region["elements"]:
            if obj["kind"] not in ("door","window"):
                continue
            neighbors=[]
            for w in runs:
                if w["kind"]!="wall":
                    continue
                if obj["kind"]=="window":
                    if min(seg_dist(pt,w["start"],w["end"]) for pt in (obj["start"],obj["end"]))<=.65*max(w["thickness"],obj["thickness"]):
                        neighbors.append(w["id"])
                    continue
                delta=(w["end"][0]-w["start"][0],w["end"][1]-w["start"][1])
                axis=(obj["end"][0]-obj["start"][0],obj["end"][1]-obj["start"][1])
                if abs(dot(delta,axis))<.995*w["span"]*obj["span"]:
                    continue
                if min(dist(a,b) for a in [w["start"],w["end"]] for b in [obj["start"],obj["end"]])<=.65*w["thickness"]:
                    neighbors.append(w["id"])
            obj["adjacent_runs"]=neighbors
            if neighbors and obj["kind"]=="door":
                obj["evidence"].append("wall_contact")
