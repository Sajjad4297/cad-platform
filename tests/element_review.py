"""Exercise the review and export code with a rollback-only synthetic job."""
from contextlib import nullcontext
from uuid import uuid4
from psycopg.types.json import Jsonb
import regions
from jobs import connect

with connect() as db, db.transaction(force_rollback=True):
    key=uuid4().hex
    db.execute("""INSERT INTO pipeline.jobs(id,filename,format,target,state,bytes)
        VALUES(%s,'synthetic.dxf','dxf','parser','complete',1)""",(key,))
    sample=dict(id="test",kind="plan",handles=["A"],review=None,
                references=[dict(id="A:0",length=400)],
                elements=[dict(kind="door",id="test-1",decision="pending",fingerprint=key,span=90,thickness=10)])
    db.execute("INSERT INTO pipeline.recognition(job_id,report) VALUES (%s,%s)",
               (key,Jsonb(dict(regions=[sample],declared_metres_per_unit=.001))))
    regions.connect=lambda:nullcontext(db)
    def save(rev,**kwargs):
        return regions.recognition(key,"recognition",dict(id="test",revision=rev,**kwargs))[0]
    def export():
        return regions.recognition(key,"elements")[1]["views"]
    other=uuid4().hex
    db.execute("""INSERT INTO pipeline.jobs(id,filename,format,target,state,bytes)
        VALUES(%s,'other.dxf','dxf','parser','complete',1)""",(other,))
    sample["elements"].append(dict(sample["elements"][0],id="test-2",decision="rejected"))
    db.execute("INSERT INTO pipeline.recognition(job_id,report) VALUES (%s,%s)",
               (other,Jsonb(dict(regions=[sample]))))
    def hints():
        item=regions.recognition(other,"recognition")[1]["regions"][0]["elements"][0]
        assert item["decision"]=="pending"
        return item["matches"]
    assert save(0,element_id="test-1",decision="accepted")==200
    assert hints()==dict(in_drawing=2,accepted=1,rejected=1)
    assert not export()
    assert save(0,element_id="test-1",decision="rejected")==409
    assert save(1,kind="plan",level="Ground",reference="A:0",metres=4,repeats=1)==200
    assert export()[0]["elements"][0]["span_m"]==.9
    assert save(2,element_id="test-1",decision="rejected")==200
    assert not export()[0]["elements"]
    assert hints()==dict(in_drawing=2,accepted=0,rejected=2)
    assert save(3,element_id="test-1",decision="pending")==200
    assert hints()==dict(in_drawing=2,accepted=0,rejected=1)
print("Review persistence, revision control, calibration and export gating passed")
