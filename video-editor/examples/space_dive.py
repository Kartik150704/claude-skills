# First half of the infinite zoom: from the end of a globe-journey scene down to a city, through clouds.
# Run: TILT=0 PAN=0 Blender -b GLOBE.blend --python space_dive.py -- OUT.blend
# Set B to the city (lat, lon) and F0/END0 to the globe frames to start from. TILT and PAN (degrees) match the first frame.
import bpy,math,sys
from mathutils import Vector,Matrix
sc=bpy.context.scene; earth=bpy.data.objects['Earth']; cam=bpy.data.objects['Camera']; ctl=bpy.data.objects['CONTROLS']
F0,NF=465,45; END0=495
def ll(lat,lon,r=1):
    a,b=math.radians(lat),math.radians(lon); return Vector((math.cos(a)*math.cos(b),math.cos(a)*math.sin(b),math.sin(a)))*r
def fcs(o): return [c for l in o.animation_data.action.layers for s in l.strips for b in s.channelbags for c in b.fcurves]
for c in fcs(earth): c.extrapolation='LINEAR'
base={}
for f in range(F0,F0+NF+1):
    sc.frame_set(min(f,END0)); base[f]=(cam.location.copy(),cam.rotation_quaternion.copy())
import os
TILT=float(os.environ.get('TILT','0')); PAN=float(os.environ.get('PAN','0'))
from mathutils import Quaternion
for f in base:
    c,q=base[f]; r=Vector((0,0,1)).cross(c).normalized(); Q=Quaternion((0,0,1),math.radians(PAN))@Quaternion(r,math.radians(-TILT)); base[f]=(Q@c,Q@q)
B=(40.71,-74.01); tc=ll(B[0]-0.25,B[1],1.010); tl=ll(B[0],B[1],1.0)
for f in range(F0,F0+NF+1):
    u=(f-F0)/NF; k=0.12*u*u+0.88*u**2.6
    c1,q1=base[f]; d1,d2=c1.normalized(),tc.normalized(); h=math.exp(math.log(c1.length-1)*(1-k)+math.log(tc.length-1)*k)+1
    m=k*k*(3-2*k); m=min(1,1-(1-k)**2.2); an=d1.angle(d2); d=(d1*math.sin((1-m)*an)+d2*math.sin(m*an))/math.sin(an); c=d*h
    z=(c-tl).normalized(); x=Vector((0,0,1)).cross(z).normalized(); y=z.cross(x); q2=Matrix((x,y,z)).transposed().to_quaternion()
    if q1.dot(q2)<0: q2.negate()
    a=min(1,u/0.62); a=a*a*(3-2*a); q=q1.slerp(q2,a)
    cam.location=c; cam.rotation_quaternion=q; cam.keyframe_insert('location',frame=f); cam.keyframe_insert('rotation_quaternion',frame=f)
    ctl['Size']=min(max(0.2,min(1.1,(base[f][0].length-1)/3.4)),(h-1)/3.4*1.0+0.0005); ctl.keyframe_insert('["Size"]',frame=f)
cam.data.clip_start=0.0005
# clouds over New York, in three layers, fading in on the way down
for i,(alt,scale,lo) in enumerate(((0.034,7,.53),(0.020,13,.51),(0.012,24,.50))):
    n=48; w=16; V=[ll(B[0]-w+2*w*j/n,B[1]-w*1.4+2.8*w*i_/n,1+alt) for j in range(n+1) for i_ in range(n+1)]
    P=[(j*(n+1)+i_,j*(n+1)+i_+1,(j+1)*(n+1)+i_+1,(j+1)*(n+1)+i_) for j in range(n) for i_ in range(n)]
    me=bpy.data.meshes.new('Cloud%d'%i); me.from_pydata(V,[],P); me.shade_smooth(); o=bpy.data.objects.new('Cloud%d'%i,me); sc.collection.objects.link(o); o.parent=earth; o.visible_shadow=False
    mt=bpy.data.materials.new('Cloud%d'%i); mt.use_nodes=True; t=mt.node_tree; t.nodes.clear(); mt.surface_render_method='BLENDED'; me.materials.append(mt)
    tcn=t.nodes.new('ShaderNodeTexCoord'); no=t.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=scale; no.inputs['Detail'].default_value=9; no.inputs['Roughness'].default_value=.62; t.links.new(tcn.outputs['Object'],no.inputs['Vector'])
    mr=t.nodes.new('ShaderNodeMapRange'); mr.interpolation_type='SMOOTHSTEP'; t.links.new(no.outputs[0],mr.inputs[0]); mr.inputs[1].default_value=lo; mr.inputs[2].default_value=lo+.22
    # soft edge of the patch
    ds=t.nodes.new('ShaderNodeVectorMath'); ds.operation='DISTANCE'; t.links.new(tcn.outputs['Object'],ds.inputs[0]); ds.inputs[1].default_value=ll(*B,1+alt)
    ed=t.nodes.new('ShaderNodeMapRange'); ed.interpolation_type='SMOOTHSTEP'; t.links.new(ds.outputs['Value'],ed.inputs[0]); ed.inputs[1].default_value=.27; ed.inputs[2].default_value=.03
    mu=t.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; t.links.new(mr.outputs[0],mu.inputs[0]); t.links.new(ed.outputs[0],mu.inputs[1])
    fa=t.nodes.new('ShaderNodeMath'); fa.operation='MULTIPLY'; t.links.new(mu.outputs[0],fa.inputs[0])
    for f,v in ((F0+17,0),(F0+33,.85)): fa.inputs[1].default_value=v; fa.inputs[1].keyframe_insert('default_value',frame=f)
    em=t.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value=(.86,.91,1,1); em.inputs[1].default_value=1.0
    tr=t.nodes.new('ShaderNodeBsdfTransparent'); mx=t.nodes.new('ShaderNodeMixShader'); t.links.new(fa.outputs[0],mx.inputs[0]); t.links.new(tr.outputs[0],mx.inputs[1]); t.links.new(em.outputs[0],mx.inputs[2])
    ou=t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(mx.outputs[0],ou.inputs[0])
sc.frame_end=F0+NF; bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
