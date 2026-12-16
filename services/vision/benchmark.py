import time
start=time.perf_counter()
import torch
import cv2
import segmentation_models_pytorch as smp
from safetensors.torch import load_file
torch.set_num_threads(2)
cv2.setNumThreads(1)
model=smp.Unet(encoder_name="resnet34",encoder_weights=None,in_channels=3,classes=4)
print(model.load_state_dict(load_file("/model.safetensors"),strict=True))
model.eval()
print("loaded",time.perf_counter()-start)
import resource,json,hashlib
from pathlib import Path
import numpy as np
from render import View,primitives,clean
out=Path('/output')
cad=json.load(open('/parsed.json'))
report=json.load(open('/recognition.json'))
colors=[(0,0,0),(111,127,0),(10,110,219),(230,95,32)] # BGR
names=['background','wall','door','window']
result={"job":report["job_id"],"revision":report["revision"],"model":"Yytsi/floorplan-to-3d-walls","torch":torch.__version__,"smp":smp.__version__,"floors":[]}

def compare(view,region,mask,mono,prefix):
    base=cv2.cvtColor((mono*.47+135).astype(np.uint8),cv2.COLOR_GRAY2BGR)
    vision=base.copy()
    rules=base.copy()
    stats={}
    for label,name in enumerate(names[1:],1):
        fg=(mask==label).astype('uint8')
        vision[fg>0]=colors[label]
        n,ids,blobs,_=cv2.connectedComponentsWithStats(fg,8)
        patches=[i for i in range(1,n) if blobs[i,cv2.CC_STAT_AREA]>=8]
        edges=np.zeros_like(fg)
        near=cv2.dilate(fg,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)))
        candidates=[]
        supported=total=0
        for o in region["elements"]:
            if o["kind"]!=name:continue
            p,q=view.pixels([o["start"],o["end"]])
            a,b=map(tuple,np.rint([p,q]).astype(int))
            cv2.line(rules,a,b,colors[label],3 if label==1 else 5,cv2.LINE_AA)
            cv2.line(edges,a,b,1,1)
            pts=np.rint(np.linspace(p,q,max(2,int(np.linalg.norm(q-p)*3)))).astype(int)
            valid=((pts>=0)&(pts<512)).all(axis=1)
            hits=int(near[pts[valid,1],pts[valid,0]].sum())
            fraction=hits/len(pts)
            supported+=hits
            total+=len(pts)
            candidates.append(dict(id=o['id'],coverage=round(fraction,4),supported=fraction>=.5))
        close=cv2.dilate(edges,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
        stats[name]=dict(model_pixels=int(fg.sum()),patches_8px=len(patches),engine_count=len(candidates),
            supported=sum(o['supported'] for o in candidates),coverage=round(supported/total,4) if total else None,
            model_near_engine=round(float(close[fg>0].mean()),4) if fg.any() else None,candidates=candidates)
    for suffix,img in [('input',mono),('rules',rules),('model',vision),('labels',mask)]:
        cv2.imwrite(str(out/(prefix+'-'+suffix+'.png')),img)
    return stats

with torch.inference_mode():
    for region in report["regions"]:
        if region['kind']!='plan':continue
        paths=primitives(cad,region)
        view=View(paths)
        cleaned=View(clean(paths))
        row=dict(title=region["title"],id=region["id"],units_per_pixel=1/view.k,center=view.center.tolist(),runs=[])
        result["floors"].append(row)
        for variant,width in [('normal',4),('thin',2),('bold',9),('clean',4),('clean-thin',2),('clean-bold',9)]:
            if variant.startswith('clean'):
                view=cleaned
            mono,array,valid=view.render(width)
            tensor=torch.from_numpy(array).permute(2,0,1).contiguous().unsqueeze(0)
            t=time.perf_counter()
            logits=model(tensor)
            assert logits.shape==(1,4,512,512) and torch.isfinite(logits).all()
            mask=logits.argmax(dim=1)[0].byte().numpy()
            elapsed=time.perf_counter()-t
            mask[~valid]=0
            stats=compare(view,region,mask,mono,region['id']+'-'+variant)
            row['runs'].append(dict(variant=variant,paths=len(view.paths),center=view.center.tolist(),units_per_pixel=1/view.k,seconds=round(elapsed,3),stats=stats))
            print(region['title'],variant,round(elapsed,3),[(k,a['model_pixels'],a['supported'],a['engine_count'],a['coverage']) for k,a in stats.items()])
result['peak_rss_mib']=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)
result['process_seconds']=round(time.perf_counter()-start,2)
print(result['peak_rss_mib'],result['process_seconds'])
(out/'results.json').write_text(json.dumps(result,indent=2))
