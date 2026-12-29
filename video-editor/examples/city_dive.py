# Second half of the infinite zoom: city, room, desk and live screen. See references/scene-recipes.md.
# Run: Blender -b --factory-startup --python city_dive.py -- FOLDER     (FOLDER holds desktop.png; saves city.blend there)
import bpy,math,random,sys
from mathutils import Vector,Matrix
random.seed(11); S=sys.argv[sys.argv.index('--')+1]; NF=75
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc=bpy.context.scene; sc.render.fps=30; sc.render.resolution_x,sc.render.resolution_y=1920,1080; sc.frame_start,sc.frame_end=1,NF
def mat(n):
    m=bpy.data.materials.new(n); m.use_nodes=True; m.node_tree.nodes.clear(); return m,m.node_tree
def N(t,k,**kw):
    n=t.nodes.new(k)
    for a,b in kw.items(): setattr(n,a,b)
    return n
def M(t,op,a,b=None,c=None):
    n=N(t,'ShaderNodeMath',operation=op)
    for i,x in enumerate((a,b,c)):
        if x is None: continue
        if hasattr(x,'links'): t.links.new(x,n.inputs[i])
        else: n.inputs[i].default_value=x
    return n.outputs[0]
HAZE=(.34,.20,.30,1)
def finish(t,sh,haze=3000):
    cd=N(t,'ShaderNodeCameraData'); f=M(t,'SUBTRACT',1.0,M(t,'EXPONENT',M(t,'DIVIDE',cd.outputs['View Distance'],-float(haze))))
    e=N(t,'ShaderNodeEmission'); e.inputs[0].default_value=HAZE; mx=N(t,'ShaderNodeMixShader'); t.links.new(f,mx.inputs[0]); t.links.new(sh,mx.inputs[1]); t.links.new(e.outputs[0],mx.inputs[2])
    t.links.new(mx.outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0])
def simple(n,col,rough=.6,metal=0,em=None,es=0,haze=None):
    m,t=mat(n); b=N(t,'ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if em: b.inputs['Emission Color'].default_value=(*em,1); b.inputs['Emission Strength'].default_value=es
    if haze: finish(t,b.outputs[0],haze)
    else: t.links.new(b.outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0])
    return m
def boxes(name,L,m,attr=False):
    V=[];F=[];C=[]
    for (x0,x1,y0,y1,z0,z1,*r) in L:
        i=len(V); V+=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        F+=[(i,i+3,i+2,i+1),(i+4,i+5,i+6,i+7),(i,i+1,i+5,i+4),(i+1,i+2,i+6,i+5),(i+2,i+3,i+7,i+6),(i+3,i,i+4,i+7)]; C+=[r[0] if r else 0]*6
    me=bpy.data.meshes.new(name); me.from_pydata(V,[],F)
    if attr:
        a=me.attributes.new('rnd','FLOAT','FACE'); a.data.foreach_set('value',C)
    me.materials.append(m); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
# --- facade: procedural windows
m,t=mat('Facade'); g=N(t,'ShaderNodeNewGeometry'); sp=N(t,'ShaderNodeSeparateXYZ'); t.links.new(g.outputs['Position'],sp.inputs[0]); sn=N(t,'ShaderNodeSeparateXYZ'); t.links.new(g.outputs['Normal'],sn.inputs[0])
rn=N(t,'ShaderNodeAttribute',attribute_name='rnd').outputs['Fac']; ax=M(t,'ABSOLUTE',sn.outputs[0])
h=M(t,'ADD',M(t,'MULTIPLY',sp.outputs[1],ax),M(t,'MULTIPLY',sp.outputs[0],M(t,'SUBTRACT',1.0,ax)))
u=M(t,'DIVIDE',h,3.2); v=M(t,'DIVIDE',sp.outputs[2],3.7); fu,fv=M(t,'FRACT',M(t,'ADD',u,1000.0)),M(t,'FRACT',v)
win=M(t,'MULTIPLY',M(t,'MULTIPLY',M(t,'GREATER_THAN',fu,.16),M(t,'LESS_THAN',fu,.84)),M(t,'MULTIPLY',M(t,'GREATER_THAN',fv,.2),M(t,'LESS_THAN',fv,.86)))
win=M(t,'MULTIPLY',win,M(t,'LESS_THAN',M(t,'ABSOLUTE',sn.outputs[2]),.5))
cv=N(t,'ShaderNodeCombineXYZ'); t.links.new(M(t,'FLOOR',u),cv.inputs[0]); t.links.new(M(t,'FLOOR',v),cv.inputs[1]); t.links.new(rn,cv.inputs[2]); wn=N(t,'ShaderNodeTexWhiteNoise',noise_dimensions='3D'); t.links.new(cv.outputs[0],wn.inputs['Vector'])
lit=M(t,'MULTIPLY',win,M(t,'POWER',M(t,'MAXIMUM',M(t,'DIVIDE',M(t,'SUBTRACT',wn.outputs['Value'],.6),.4),0.0),.8))
cr=N(t,'ShaderNodeValToRGB'); t.links.new(rn,cr.inputs[0]); R=cr.color_ramp; R.elements[0].color=(.05,.05,.075,1); R.elements[1].color=(.22,.16,.14,1)
for p,c in ((.3,(.13,.085,.075,1)),(.55,(.08,.105,.15,1)),(.8,(.18,.165,.17,1))): R.elements.new(p).color=c
mc=N(t,'ShaderNodeMix',data_type='RGBA'); t.links.new(win,mc.inputs[0]); t.links.new(cr.outputs[0],mc.inputs[6]); mc.inputs[7].default_value=(.035,.05,.08,1)
b=N(t,'ShaderNodeBsdfPrincipled'); t.links.new(mc.outputs[2],b.inputs['Base Color']); t.links.new(M(t,'SUBTRACT',.75,M(t,'MULTIPLY',win,.55)),b.inputs['Roughness'])
tint=N(t,'ShaderNodeMix',data_type='RGBA'); tint.inputs[6].default_value=(1,.48,.16,1); tint.inputs[7].default_value=(1,.80,.55,1); sc_=N(t,'ShaderNodeSeparateColor'); t.links.new(wn.outputs['Color'],sc_.inputs[0]); t.links.new(sc_.outputs[1],tint.inputs[0]); t.links.new(tint.outputs[2],b.inputs['Emission Color']); t.links.new(M(t,'MULTIPLY',lit,1.0),b.inputs['Emission Strength']); finish(t,b.outputs[0]); FAC=m
# --- city blocks (camera arrives along -Y at height 140)
L=[];cars=[];PX,PY=92,74
for ix in range(-19,20):
    for iy in range(-24,20):
        cx,cy=ix*PX,iy*PY+20
        for sx in (-1,1):
            for sy in (-1,1):
                x,y=cx+sx*18.5,cy+sy*14.5; w,d=random.uniform(14,17.5),random.uniform(11,13.8)
                if abs(x)<40 and -20<y<62: continue
                H=random.uniform(18,62)+(random.random()**5)*230*math.exp(-((cx/900)**2+(cy/1000)**2))+45*math.exp(-((cx/500)**2+(cy/600)**2))
                if abs(x)<75 and y<0: H=min(H,random.uniform(35,92))
                r=random.random(); L.append((x-w,x+w,y-d,y+d,0,H,r))
                if H>80: k=random.uniform(.5,.75); q=H*random.uniform(1.1,1.35); q=min(q,96) if abs(x)<75 and y<0 else q; L.append((x-w*k,x+w*k,y-d*k,y+d*k,H,q,r))
                for _ in range(2): a,c=random.uniform(-.6,.6)*w,random.uniform(-.6,.6)*d; L.append((x+a-2,x+a+2,y+c-2,y+c+2,H,H+random.uniform(2,5),r))
        for _ in range(5): s=random.choice((-1,1)); cars.append((cx+PX/2+s*2.6-1,cx+PX/2+s*2.6+1,cy+random.uniform(-37,37),0,0.4,1.6,s))
cars=[(a,b_,c,c+4.4,e,f_,s) for a,b_,c,_,e,f_,s in cars]
# target tower with one real opening
x0,x1,z0,z1=-2.5,2.5,138.75,141.75; T=.77
L+=[(-24,x0,0,40,0,190,T),(x1,24,0,40,0,190,T),(x0,x1,0,40,0,z0-.25,T),(x0,x1,0,40,z1+.25,190,T),(x0,x1,7,40,z0-.25,z1+.25,T),(-15,15,6,34,190,214,T)]
boxes('City',L,FAC,True)
boxes('Cars white',[c for c in cars if c[6]>0],simple('Head',(1,1,1),em=(1,.86,.6),es=3)); boxes('Cars red',[c for c in cars if c[6]<0],simple('Tail',(1,0,0),em=(1,.12,.05),es=2.5))
boxes('Ground',[(-5000,5000,-5000,5000,-1,0)],simple('Ground',(.05,.05,.06),.9,haze=2600)); boxes('River',[(1790,2350,-5000,5000,0,.3)],simple('River',(.03,.08,.14),.25,haze=2600))
# --- room
boxes('Room',[(x0,x0+.03,.2,7,z0,z1),(x1-.03,x1,.2,7,z0,z1),(x0,x1,5.0,5.2,z0,z1)],simple('Wall',(.17,.15,.24),.9)); boxes('Ceiling',[(x0,x1,.2,7,z1-.03,z1+.24)],simple('Ceil',(.3,.28,.34),.9)); boxes('Floor',[(x0,x1,.2,7,z0-.24,z0)],simple('Floor',(.22,.12,.07),.5))
boxes('Window frame',[(x0-.12,x0+.06,-.12,.25,z0-.1,z1+.1),(x1-.06,x1+.12,-.12,.25,z0-.1,z1+.1),(x0-.1,x1+.1,-.12,.25,z1-.05,z1+.12),(x0-.1,x1+.1,-.2,.3,z0-.12,z0+.05)],simple('Frame',(.75,.74,.72),.4))
CZ=140.25; W=1.2; H_=W*9/16; SY=4.2; wood=simple('Wood',(.30,.16,.08),.45); dark=simple('Dark',(.012,.012,.015),.35); alu=simple('Alu',(.62,.63,.66),.32,.9)
boxes('Desk',[(-1.5,1.5,3.55,4.95,139.45,139.52),(-1.45,-1.38,3.6,4.9,z0,139.45),(1.38,1.45,3.6,4.9,z0,139.45)],wood)
def rbox(n,b,m,r):
    o=boxes(n,[b],m); mo=o.modifiers.new('b','BEVEL'); mo.width=r; mo.segments=5; o.data.shade_smooth(); return o
bz=.022; rbox('Monitor',(-W/2-bz,W/2+bz,SY+.002,SY+.04,CZ-H_/2-bz,CZ+H_/2+bz),dark,.012)
rbox('Stand',(-.13,.13,SY+.05,SY+.075,139.52,CZ),alu,.01); rbox('Foot',(-.17,.17,SY-.1,SY+.14,139.52,139.535),alu,.006)
rbox('Keyboard',(-.27,.17,3.72,3.86,139.52,139.54),alu,.008); boxes('Keys',[(-.258+i*.0325,-.231+i*.0325,3.735+j*.03,3.758+j*.03,139.54,139.546) for i in range(13) for j in range(4)],simple('Keys',(.85,.85,.87),.5)); rbox('Mouse',(.27,.335,3.72,3.83,139.52,139.55),simple('Mouse',(.9,.9,.92),.3),.015)
boxes('Shelf',[(-1.9,1.9,4.75,5.0,141.12,141.16)],wood)
bk=[];x=-1.75
while x<1.7:
    w=random.uniform(.03,.06)
    if random.random()<.8: bk.append((x,x+w,4.78,4.97,141.16,141.16+random.uniform(.2,.32),random.random()))
    x+=w+.004
for i,c in enumerate(((.5,.09,.2),(.08,.2,.45),(.7,.45,.12),(.6,.58,.55))): boxes('Books%d'%i,[b for j,b in enumerate(bk) if j%4==i],simple('Book%d'%i,c,.7))
bpy.ops.mesh.primitive_cone_add(radius1=.13,radius2=.08,depth=.17,location=(-1.12,4.35,140.02)); bpy.context.object.data.materials.append(simple('Lamp',(1,.8,.5),em=(1,.62,.28),es=2.2)); bpy.ops.mesh.primitive_cylinder_add(radius=.012,depth=.45,location=(-1.12,4.35,139.74)); bpy.context.object.data.materials.append(alu)
bpy.ops.mesh.primitive_cone_add(radius1=.07,radius2=.1,depth=.17,location=(1.12,4.35,139.605)); bpy.context.object.data.materials.append(simple('Pot',(.8,.78,.74),.6))
lv=[];lf=[]
for i in range(26):
    a=random.uniform(0,6.28); r=random.uniform(.1,.26); z=random.uniform(.15,.5); c=Vector((1.12,4.35,139.69)); p=c+Vector((math.cos(a)*r,math.sin(a)*r,z)); s=Vector((-math.sin(a),math.cos(a),0))*.035; mid=c.lerp(p,.62)+Vector((0,0,.05)); k=len(lv); lv+=[c,mid+s,p,mid-s]; lf.append((k,k+1,k+2,k+3))
me=bpy.data.meshes.new('Leaves'); me.from_pydata(lv,[],lf); me.materials.append(simple('Leaf',(.07,.27,.10),.5)); sc.collection.objects.link(bpy.data.objects.new('Leaves',me))
# --- the live screen
me=bpy.data.meshes.new('Screen'); me.from_pydata([(-W/2,SY,CZ-H_/2),(W/2,SY,CZ-H_/2),(W/2,SY,CZ+H_/2),(-W/2,SY,CZ+H_/2)],[],[(0,1,2,3)]); uv=me.uv_layers.new()
for i,q in enumerate(((0,0),(1,0),(1,1),(0,1))): uv.data[i].uv=q
m,t=mat('Screen'); im=N(t,'ShaderNodeTexImage',image=bpy.data.images.load(S+'/desktop.png')); im.extension='EXTEND'; e=N(t,'ShaderNodeEmission'); t.links.new(im.outputs[0],e.inputs[0]); t.links.new(e.outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0]); me.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('Screen',me))
def light(n,k,loc,e,col,size=1,rot=(0,0,0)):
    l=bpy.data.lights.new(n,k); l.energy=e; l.color=col
    if k=='AREA': l.size=size
    o=bpy.data.objects.new(n,l); o.location=loc; o.rotation_euler=rot; sc.collection.objects.link(o); return o
light('Room','AREA',(0,2.2,141.65),30,(1,.80,.62),2.2); light('Back glow','AREA',(0,4.6,CZ),16,(.62,.25,1),.8,(math.radians(90),0,0)); light('Lamp','POINT',(-1.12,4.2,140.0),7,(1,.6,.3))
su=light('Sun','SUN',(0,0,900),2.6,(1,.52,.28)); su.data.angle=.02; su.rotation_euler=Vector((-.80,-.5,.30)).to_track_quat('Z','Y').to_euler()
wd=bpy.data.worlds.new('W'); sc.world=wd; wd.use_nodes=True; t=wd.node_tree; t.nodes.clear(); tc=N(t,'ShaderNodeTexCoord'); s_=N(t,'ShaderNodeSeparateXYZ'); t.links.new(tc.outputs['Generated'],s_.inputs[0]); r_=N(t,'ShaderNodeValToRGB'); t.links.new(s_.outputs[2],r_.inputs[0]); R=r_.color_ramp; R.elements[0].color=HAZE; R.elements[1].color=(.05,.10,.32,1); R.elements.new(.10).color=(.95,.42,.26,1); R.elements.new(.32).color=(.30,.20,.42,1); bg=N(t,'ShaderNodeBackground'); t.links.new(r_.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.42; t.links.new(bg.outputs[0],N(t,'ShaderNodeOutputWorld').inputs[0])
# --- cloud decks to fall through
for i,(z,lo) in enumerate(((1330,.44),(1130,.49),(930,.55))):
    me=bpy.data.meshes.new('Deck%d'%i); me.from_pydata([(-6000,-6000,z),(6000,-6000,z),(6000,6000,z),(-6000,6000,z)],[],[(0,1,2,3)]); o=bpy.data.objects.new('Deck%d'%i,me); sc.collection.objects.link(o); o.visible_shadow=False
    m,t=mat('Deck%d'%i); m.surface_render_method='BLENDED'; me.materials.append(m); tc=N(t,'ShaderNodeTexCoord'); no=N(t,'ShaderNodeTexNoise'); no.inputs['Scale'].default_value=.0032; no.inputs['Detail'].default_value=10; no.inputs['Roughness'].default_value=.6; mp=N(t,'ShaderNodeMapping'); mp.inputs[1].default_value=(i*991,i*377,0); t.links.new(tc.outputs['Object'],mp.inputs[0]); t.links.new(mp.outputs[0],no.inputs['Vector'])
    mr=N(t,'ShaderNodeMapRange',interpolation_type='SMOOTHSTEP'); t.links.new(no.outputs[0],mr.inputs[0]); mr.inputs[1].default_value=lo; mr.inputs[2].default_value=lo+.24; cd=N(t,'ShaderNodeCameraData'); nr=N(t,'ShaderNodeMapRange'); t.links.new(cd.outputs['View Distance'],nr.inputs[0]); nr.inputs[1].default_value=20; nr.inputs[2].default_value=160
    e=N(t,'ShaderNodeEmission'); e.inputs[0].default_value=(.95,.74,.74,1); tr=N(t,'ShaderNodeBsdfTransparent'); mx=N(t,'ShaderNodeMixShader'); t.links.new(M(t,'MULTIPLY',M(t,'MULTIPLY',mr.outputs[0],nr.outputs[0]),.95),mx.inputs[0]); t.links.new(tr.outputs[0],mx.inputs[1]); t.links.new(e.outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0])
# --- camera: falls out of the sky, levels off, goes through the window, stops with the screen exactly filling the frame
cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=35; cam.data.sensor_width=36; cam.data.clip_start=.05; cam.data.clip_end=9000; cam.rotation_mode='QUATERNION'
P=Vector((0,SY,CZ)); s0,s1=math.log(1650),math.log(W*35/36); TT=(NF-1)/30; v0,v1=-3.6,-.9; prev=None
def ss(x): x=max(0,min(1,x)); return x*x*x*(x*(x*6-15)+10)
for f in range(1,NF+1):
    u=(f-1)/(NF-1); s=(2*u**3-3*u*u+1)*s0+(u**3-2*u*u+u)*v0*TT+(-2*u**3+3*u*u)*s1+(u**3-u*u)*v1*TT; k=ss((s-math.log(70))/(math.log(2400)-math.log(70)))
    el,az=math.radians(80)*k,math.radians(48)*k; c=P+Vector((-math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))*math.exp(s)
    z=(c-P).normalized(); x=Vector((0,0,1)).cross(z).normalized(); q=Matrix((x,z.cross(x),z)).transposed().to_quaternion()
    if prev and prev.dot(q)<0: q.negate()
    prev=q.copy(); cam.location=c; cam.rotation_quaternion=q; cam.keyframe_insert('location',frame=f); cam.keyframe_insert('rotation_quaternion',frame=f)
g=bpy.data.node_groups.new('Glow','CompositorNodeTree'); sc.compositing_node_group=g; g.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor'); rl=g.nodes.new('CompositorNodeRLayers'); gl=g.nodes.new('CompositorNodeGlare'); ou=g.nodes.new('NodeGroupOutput'); g.links.new(rl.outputs[0],gl.inputs[0]); g.links.new(gl.outputs[0],ou.inputs[0])
for a,b_ in (('Type','Bloom'),('Threshold',1.05),('Strength',.35),('Size',.4)): gl.inputs[a].default_value=b_
sc.render.engine='BLENDER_EEVEE'; sc.eevee.taa_render_samples=40; sc.render.use_motion_blur=True; sc.render.motion_blur_shutter=.35; sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'
bpy.ops.wm.save_as_mainfile(filepath=S+'/city.blend')
