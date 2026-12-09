"""Blender background renderer for the MATTER runway. See README for inputs."""
import math
import os
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(os.environ.get('MATTER_WORK', '/tmp/matter'))
OUT = ROOT / 'renders'
OUT.mkdir(parents=True, exist_ok=True)
TAU = 2 * math.pi
MATERIALS = {
    'smoke':   ((.40,.23,.6), (.42,.14,1), (.87,.60,1), .44, .26, 0),
    'salt':    ((.68,.79,.82), (.27,.60,.80), (.80,.95,1), .66, .10, 0),
    'lacquer': ((.39,.017,.026), (1,.055,.12), (1,.42,.31), .16, .34, 0),
    'silk':    ((.54,.32,.135), (.94,.57,.26), (1,.82,.58), .31, .38, 0),
    'chrome':  ((.31,.42,.49), (.18,.48,1), (.65,.91,1), .19, .94, 0),
    'clay':    ((.48,.185,.101), (1,.34,.13), (1,.67,.40), .76, .0, 0),
    'glass':   ((.135,.45,.34), (.05,.85,.57), (.42,1,.81), .12, .13, .48),
    'ash':     ((.27,.30,.34), (.52,.59,.75), (.85,.87,.95), .84, .12, 0),
    'velvet':  ((.34,.06,.19), (.82,.11,.44), (1,.46,.72), .83, .01, 0),
}

def surface(name, color, rough=.5, metal=0, transmission=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color,1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Transmission Weight'].default_value = transmission
    return m

def texture(m, color, scale, strength, spread, distance):
    n = m.node_tree.nodes
    l = m.node_tree.links
    p = n.get('Principled BSDF')
    coord = n.new('ShaderNodeTexCoord')
    noise = n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 4
    noise.inputs['Roughness'].default_value = .72
    l.new(coord.outputs['Object'], noise.inputs[0])
    ramp = n.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .22
    ramp.color_ramp.elements[1].position = .78
    ramp.color_ramp.elements[0].color = (*(v * (1-spread) for v in color), 1)
    ramp.color_ramp.elements[1].color = (*(v * (1+spread) for v in color), 1)
    l.new(noise.outputs['Fac'], ramp.inputs[0]); l.new(ramp.outputs[0],p.inputs['Base Color'])
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = distance
    l.new(noise.outputs['Fac'],bump.inputs['Height']); l.new(bump.outputs[0],p.inputs['Normal'])
    return noise

def cube(name, loc, scale, mat, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat: o.data.materials.append(mat)
    if bevel:
        b = o.modifiers.new('Soft edges','BEVEL'); b.width=bevel; b.segments=3
    return o

def mesh(name, verts, faces, mat, smooth=True, parent=None):
    d = bpy.data.meshes.new(name); d.from_pydata(verts, [], faces); d.update()
    o = bpy.data.objects.new(name, d); bpy.context.collection.objects.link(o)
    if mat: d.materials.append(mat)
    for f in d.polygons: f.use_smooth = smooth
    if parent: o.parent = parent
    return o

def aim(o, point, axis='-Z'):
    o.rotation_euler = (Vector(point)-o.location).to_track_quat(axis,'Y').to_euler()

def light(name, pos, point, watts, color, size, height=None, shape='AREA'):
    l = bpy.data.lights.new(name, shape); l.energy=watts; l.color=color
    if shape == 'AREA':
        if height: l.shape='RECTANGLE'; l.size=size; l.size_y=height
        else: l.shape='DISK'; l.size=size
    else:
        l.shadow_soft_size=size
    o = bpy.data.objects.new(name,l); bpy.context.collection.objects.link(o)
    o.location=pos; aim(o,point)
    return o

def setup(key, width, height, actor=False):
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    random.seed(123)
    s=bpy.context.scene
    s.render.engine='CYCLES'; s.cycles.samples=12 if actor else 21
    s.cycles.use_denoising=os.environ.get('MATTER_DENOISE')=='1'; s.cycles.adaptive_threshold=.065 if actor else .043
    s.cycles.max_bounces=5; s.cycles.diffuse_bounces=2; s.cycles.glossy_bounces=2
    s.cycles.transmission_bounces=3; s.cycles.volume_bounces=0
    s.cycles.volume_step_rate=1.25; s.cycles.volume_max_steps=96
    s.render.resolution_x=width; s.render.resolution_y=height; s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGBA' if actor else 'RGB'
    s.render.film_transparent=actor
    s.render.use_border=False; s.render.use_crop_to_border=False
    s.world.use_nodes=True
    env=s.world.node_tree.nodes.get('Background'); env.inputs[0].default_value=(.26,.20,.34,1); env.inputs[1].default_value=.22
    s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; s.view_settings.exposure=.18
    cam=bpy.data.cameras.new('Runway camera'); cam.lens=36
    camera=bpy.data.objects.new('Runway camera',cam); bpy.context.collection.objects.link(camera)
    camera.location=(3,-21,4.75); aim(camera,(0,1.1,2.52)); s.camera=camera
    c, glow, rim, r, m, t = MATERIALS[key]
    light('Large overhead softbox',(-5,-4,10),(0,1,1),2950,(.77,.72,1),10,5)
    light('Grazing key',(-11,-3,5.4),(-1,1,2.4),1950,rim,7,2.2)
    light('Light leak', (10,3,5.6),(0,1,1.8),3450,glow,6,2.2)
    light('Runway edge', (1.1,.8,6.5),(1,-4,2),1450,rim,5,1.8)
    light('Soft front fill',(3,-13,4),(0,0,1),570,(.72,.70,1),8,5)
    return s

def nebula(loc,size,seed,color,density):
    o=cube('Drifting volume',loc,size,None)
    m=bpy.data.materials.get(f'Vapour {seed}');
    if not m:
        m=bpy.data.materials.new(f'Vapour {seed}'); m.use_nodes=True
        n=m.node_tree.nodes; l=m.node_tree.links; n.clear()
        output=n.new('ShaderNodeOutputMaterial'); volume=n.new('ShaderNodeVolumePrincipled')
        l.new(volume.outputs[0],output.inputs['Volume']); volume.inputs['Color'].default_value=(*color,1)
        volume.inputs['Anisotropy'].default_value=.24
        p=n.new('ShaderNodeTexCoord')
        def vec(op, sock, param):
            v=n.new('ShaderNodeVectorMath'); v.operation=op; l.new(sock,v.inputs[0]); v.inputs[1].default_value=param; return v.outputs['Value' if op=='DISTANCE' else 'Vector']
        def mathnode(op, inp, b):
            v=n.new('ShaderNodeMath'); v.operation=op
            if isinstance(inp,(int,float)): v.inputs[0].default_value=inp
            else: l.new(inp,v.inputs[0])
            if isinstance(b,(int,float)): v.inputs[1].default_value=b
            else: l.new(b,v.inputs[1])
            return v.outputs[0]
        gen = p.outputs['Generated']
        noise=n.new('ShaderNodeTexNoise'); noise.noise_dimensions='4D'; noise.inputs['W'].default_value=seed
        noise.inputs['Scale'].default_value=3.7; noise.inputs['Detail'].default_value=3.2
        noise.inputs['Roughness'].default_value=.67; noise.inputs['Distortion'].default_value=.37
        l.new(vec('MULTIPLY',gen,(1.16,.88,.98)), noise.inputs['Vector'])
        edge=mathnode('MULTIPLY',vec('DISTANCE',gen,(.5,.5,.5)),1.95)
        mix=mathnode('SUBTRACT',noise.outputs['Fac'],mathnode('ADD',.21,mathnode('MULTIPLY',edge,.42)))
        mix=mathnode('MULTIPLY',mathnode('MAXIMUM',mix,0),mathnode('MAXIMUM',mathnode('SUBTRACT',1,edge),0))
        l.new(mathnode('MULTIPLY',mix,density*18),volume.inputs['Density'])
    o.data.materials.append(m)
    return o

def curtain(loc, size, key, mat, hanging=False):
    vs=[]; fs=[]; w,h=size
    for j in range(45):
        t=j/44
        for i in range(125):
            u=i/124; x=(u-.5)*w
            phase=14*TAU*u+1.8*t+.85*math.sin(t*4+u*10)
            folds=(.14 if hanging else .53)*(math.sin(phase)*.74+math.sin(4*TAU*u+t*7)*.53)
            sag=math.sin(math.pi*u)**2*(1.9 if not hanging else .16)
            y=folds - .54*t + .35*math.sin(u*6+t*5)
            z=h*t-sag*(1-.72*t)+.14*math.cos(phase)*(.85 if hanging else 2)
            vs.append((loc[0]+x,loc[1]+y,loc[2]+z))
            if i and j:
                k=len(vs)-1; fs.append((k-126,k-125,k,k-1))
    cloth=mesh(key,vs,fs,mat)
    solid=cloth.modifiers.new('Fabric thickness','SOLIDIFY'); solid.thickness=.035
    return cloth

def room(key):
    c,glow,rim,r,m,t=MATERIALS[key]
    floor_col=tuple(.022+v*.062 for v in c)
    fm=surface('Wet aggregate runway',floor_col,.27,.28)
    noise=texture(fm,floor_col,7.5,.35,.66,.045)
    n=fm.node_tree.nodes; l=fm.node_tree.links
    remap=n.new('ShaderNodeMapRange'); remap.inputs['To Min'].default_value=.19; remap.inputs['To Max'].default_value=.55
    l.new(noise.outputs['Fac'],remap.inputs[0]); l.new(remap.outputs[0],n.get('Principled BSDF').inputs['Roughness'])
    cube('Runway floor',(0,3,-.21),(62,70,.44),fm)
    wc=tuple(.011+.105*v for v in c)
    wall=surface('Walls',wc,.61,.25); texture(wall,wc,1.38,.36,.52,.15)
    cube('Cyclorama wall',(0,11,4.9),(42,.5,11),wall)
    cap=surface('Set architecture',tuple(v*.64 for v in wc),.39,.36)
    texture(cap,tuple(v*.64 for v in wc),3,.25,.42,.06)
    if key in ('silk','velvet'):
        drape_color=tuple(v*.37 for v in c) if key=='silk' else c
        cloth=surface('Drapery',drape_color,.42 if key=='silk' else .78,.26)
        cloth.node_tree.nodes.get('Principled BSDF').inputs['Sheen Weight'].default_value=.38 if key=='silk' else .61
        cloth.node_tree.nodes.get('Principled BSDF').inputs['Anisotropic'].default_value=.32
        texture(cloth,drape_color,58,.22,.10,.012)
        curtain((0,8,2.4),(30,9),key,cloth,key=='velvet')
    elif key in ('lacquer','chrome','glass'):
        props=surface('Set panels',tuple(v*.43 for v in c),max(.12,r),m,t)
        for i,x in enumerate([-13,-10,-7.3,-4.65,5.7,8.2,10.95,13.8]):
            y=6.5+random.random()*3
            h=random.uniform(6.4,10.5)
            o=cube('Scenic panel',(x,y,h/2-.15),(random.uniform(1.5,2.4),random.uniform(.26,.78),h),props,.08)
            o.rotation_euler[2]=random.uniform(-.45,.42)
            if key=='glass': o.rotation_euler[1]=random.uniform(-.14,.14)
        if key=='chrome':
            for i in range(5):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=24,radius=.6+.45*i, location=(-10+i*4.8,6.1,1.0+i*.59))
                o=bpy.context.object; o.data.materials.append(props)
                for f in o.data.polygons: f.use_smooth=True
    else:
        for x in [-15,-11,-7,-3,1,5,9,13,17]:
            cube('Receding buttress',(x,10.16,5),(1.02,1.65,10.5),cap,.05)
        cube('Upper runway beam',(0,9.58,8.7),(42,1.0,.67),cap,.05)
    light('Light in the cyclorama',(-6,8,3.6),(-5,11,4.3),1850,glow,5.8,4)
    light('Light on the farside',(11,8,4),(9,11,3),1780,glow,4,6)
    if key in ('salt','ash','clay'):
        rockcolor=tuple(v*.68 for v in c)
        rockmat=surface('Mineral pieces',rockcolor,.64,.08)
        texture(rockmat,rockcolor,17,.68,.6,.08)
        for i in range(125):
            x=random.uniform(-13,13); y=random.uniform(-.5,8.7)
            if abs(x)<8 and y<2.2 and random.random()<.75: continue
            rad=random.choice([.12,.18,.3,.4,.7,1.0])*random.uniform(.3,1.4)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1 if i%3==0 else 2,radius=rad,location=(x,y,.38*rad))
            o=bpy.context.object; o.data.materials.append(rockmat)
            o.scale=(random.uniform(.65,1.55),random.uniform(.63,1.2),random.uniform(.40,1.07))
            o.rotation_euler=(random.random()*2,random.random()*.7,random.random()*7)
    if key=='smoke':
        fog=(.65,.43,.94)
        nebula((-6.7,4.4,4.51),(13,7.8,7.8),4,fog,1.12)
        nebula((-8.5,2.7,2.95),(8,6.6,7.7),3,fog,1.18)
        nebula((-4.0,5.1,6.91),(11,7.2,4.9),1,fog,.78)
        nebula((5.8,5.4,4.70),(13,7.5,8.5),15,(.65,.40,.98),.96)
        nebula((9.8,2.8,3.75),(8,7.5,6.4),32,fog,1.10)
        nebula((-1,3.2,.48),(28,12.5,1.45),21,fog,1.24)
        nebula((-8.2,-1.4,.51),(10,8.8,2.15),5,fog,1.55)
        nebula((9.5,-1.9,.42),(10,10.8,2.08),8,fog,1.60)
        nebula((-.3,7.8,5.35),(21,3.4,9.25),42,fog,.57)
        light('Smoke backlight left',(-8,7.4,2.8),(-6,1,4),3260,(.43,.21,1),5,2.4)
        light('Smoke backlight right',(11,4,2.85),(3,-1,2.5),2150,(.71,.20,1),4,2.9)
    elif key in ('salt','ash','glass'):
        nebula((-1,3.7,.45),(27,9.6,1.65),21,rim,.82)
        nebula((-9,5.5,3.4),(8,6.6,6.2),7,rim,.40)
        nebula((7.5,6.2,3.7),(12,6.6,6.7),21,rim,.47)

    word=key.upper(); data=bpy.data.curves.new(word,'FONT'); data.body=word
    data.font=bpy.data.fonts.load(str(ROOT/'display.ttf'),check_existing=True)
    data.align_x='CENTER'; data.space_character=.94; data.resolution_u=16
    data.extrude=.087 if key!='glass' else .112; data.bevel_depth=.0075; data.bevel_resolution=3
    item=bpy.data.objects.new(word,data); bpy.context.collection.objects.link(item)
    item.location=(-.16,2.1,.016); item.rotation_euler[0]=math.pi/2
    bpy.context.view_layer.update()
    width = max(v[0] for v in item.bound_box) - min(v[0] for v in item.bound_box)
    height = max(v[1] for v in item.bound_box) - min(v[1] for v in item.bound_box)
    item.scale=(17.35/width,4.62/height,6.15)
    bpy.context.view_layer.objects.active=item; item.select_set(True)
    for obj in bpy.context.selected_objects:
        if obj != item: obj.select_set(False)
    bpy.ops.object.convert(target='MESH'); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    letters=surface(f'{word} / sculpted lettering',c,r,m,t)
    detail={'smoke': (6.2,.54,.76,.112), 'salt': (31,.8,.55,.085), 'lacquer': (12,.2,.35,.016), 'silk': (31,.43,.35,.028), 'chrome': (12,.24,.2,.027), 'clay': (5,.46,.6,.077), 'glass': (12,.11,.18,.023), 'ash': (18,.77,.66,.098), 'velvet': (39,.37,.58,.025)}
    texture(letters,c,*detail[key]); p=letters.node_tree.nodes.get('Principled BSDF')
    p.inputs['Coat Weight'].default_value=.59 if key=='lacquer' else .15
    if key in ('silk','velvet'): p.inputs['Sheen Weight'].default_value=.75
    item.data.materials.append(letters)
    if key in ('lacquer','silk','chrome'):
        # An off-camera stripbox keeps the lettering readable against matching scenery.
        receivers=bpy.data.collections.new('Typography lighting mask')
        receivers.objects.link(item)
        settings={
            'lacquer': ((-3.2,-7.4,6.3), 3200, (1,.58,.50), 9.4, 3.7),
            'silk': ((-3.2,-7.4,6.3), 1840, (1,.82,.60), 9.4, 3.7),
            'chrome': ((-1.2,-10.5,1.4), 2410, (.50,.70,1), 15.0, 3.2),
        }
        pos, watts, color, width, height=settings[key]
        typography_light=light('Typography stripbox',pos,(0,2.1,2.35),watts,color,width,height)
        typography_light.light_linking.receiver_collection=receivers
    bpy.context.view_layer.update()
    return item

def path_mesh(name, rings, mat, parent, closed=True, smooth=True):
    n=len(rings[0]); verts=[v for ring in rings for v in ring]; faces=[]
    for j in range(1,len(rings)):
        for i in range(n if closed else n-1):
            k=(i+1)%n; faces.append(((j-1)*n+i,(j-1)*n+k,j*n+k,j*n+i))
    if closed:
        faces.extend([tuple(range(n-1,-1,-1)),tuple(range(len(verts)-n,len(verts)))])
    return mesh(name,verts,faces,mat,smooth,parent)

def seamed(o, subdiv=1, thickness=0):
    if subdiv:
        s=o.modifiers.new('Tailored curves','SUBSURF'); s.levels=subdiv; s.render_levels=subdiv
    if thickness:
        s=o.modifiers.new('Cloth thickness','SOLIDIFY'); s.thickness=thickness
    return o

def tube(name,sections,mat,root,wrinkle=0):
    rings=[]; length=len(sections)
    for i,(center,rx,ry) in enumerate(sections):
        center=Vector(center)
        tangent=Vector(sections[max(0,i-1)][0])-Vector(sections[min(i+1,length-1)][0]); tangent.normalize()
        axis=Vector((1,0,0)); axis=(axis-tangent*tangent.dot(axis)).normalized()
        cross=tangent.cross(axis).normalized()
        ring=[]
        for j in range(28):
            a=j*TAU/28; folds=1+wrinkle*(.5*math.sin(7*a+i*2.7)+.48*math.sin(4*a-i*1.8))
            ring.append(center+folds*(axis*math.cos(a)*rx+cross*math.sin(a)*ry))
        rings.append(ring)
    return seamed(path_mesh(name,rings,mat,root),1)

def garment(name, sections, mat, root, opening, folds, phase=0):
    rings=[]
    for j,(z,dx,dy,wx,wy) in enumerate(sections):
        ring=[]
        for i in range(65):
            a=(i/64-.5)*(TAU-opening[j]*2)+math.pi
            flutter=folds[j]*(.54*math.cos(a*8+j*.33)+.27*math.cos(a*13-j*.6)+.2*math.cos(a*19+j*.5))
            lift=(1-j/(len(sections)-1))**2 * (.10*math.cos(a*3+.4)+.07*math.sin(phase-a*2))
            ring.append((dx+(wx+flutter)*math.sin(a),dy-(wy+flutter)*math.cos(a),z+lift))
        rings.append(ring)
    return seamed(path_mesh(name,rings,mat,root,False),1,.024), rings

def line(name, points, mat, root, radius=.012):
    data=bpy.data.curves.new(name,'CURVE'); data.dimensions='3D'; data.resolution_u=12; data.bevel_depth=radius; data.bevel_resolution=2
    spline=data.splines.new('BEZIER'); spline.bezier_points.add(len(points)-1)
    for p,co in zip(spline.bezier_points,points):
        p.co=co; p.handle_left_type='AUTO'; p.handle_right_type='AUTO'
    o=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(o); o.parent=root; data.materials.append(mat)
    return o

def ellipsoid(name,loc,scale,mat,root):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16)
    o=bpy.context.object; o.name=name; o.parent=root; o.location=loc; o.scale=scale
    o.data.materials.append(mat)
    for f in o.data.polygons: f.use_smooth=True
    return o

_HEAD=None

def head(parent, shift, tint):
    global _HEAD
    if _HEAD is None:
        allv=[]; face=[]; group=''
        for l in (ROOT/'base.obj').open():
            s=l.split()
            if not s: continue
            if s[0]=='v': allv.append(tuple(map(float,s[1:4])))
            elif s[0]=='g': group=s[1]
            elif s[0]=='f' and group=='body':
                ids=tuple(int(x.split('/')[0])-1 for x in s[1:])
                if min(allv[i][1] for i in ids)>5.73: face.append(ids)
        unique=sorted(set(k for f in face for k in f)); m={k:i for i,k in enumerate(unique)}
        _HEAD=([(allv[k][0]*.223,-(allv[k][2]-.31)*.223,(allv[k][1]-6)*.223+3.11) for k in unique], [[m[k] for k in f] for f in face])
    root=bpy.data.objects.new('Head pivot',None); bpy.context.collection.objects.link(root); root.parent=parent
    root.location.z=shift; root.rotation_euler=(.037,-.037,.145)
    skin=surface('Warm skin',tint,.55); texture(skin,tint,80,.19,.17,.017)
    p=skin.node_tree.nodes.get('Principled BSDF'); p.inputs['Subsurface Weight'].default_value=.065
    mesh('Head and neck (MakeHuman CC0)',*_HEAD,skin,True,root)
    hair=surface('Black waved hair',(.019,.012,.026),.32,.26)
    shine=surface('Hair filaments',(.038,.022,.039),.41,.29)
    def hairp(t,a):
        extent=1.57+.35*math.cos(a)+.24*math.cos(2*a+.7)
        p=t*extent
        wave=1+.04*math.sin(a*13+p*7)+.03*math.cos(a*18-p*4)
        return (.182*math.sin(a)*math.sin(p)*wave+.022*t, .052+.221*math.cos(a)*math.sin(p)*wave, 3.473+.242*math.cos(p)+.018*math.cos(2*a+p*2)*math.sin(p))
    rings=[[hairp(t/26,i*TAU/76) for i in range(76)] for t in range(1,27)]
    path_mesh('Swept hair',rings,hair,root)
    for j in range(57):
        a=j*TAU/57
        line('Combed ridge',[hairp(t,a+.38*(1-t)**2) for t in [.19,.29,.41,.57,.72,.89,.98]],shine if j%4==0 else hair,root,.005 if j%4==0 else .003)
    metal=surface('Pale silver earring',(.73,.62,.65),.21,.82)
    for x in [-.172,.172]:
        line('Silver ear cuff',[(x,.011,3.376),(x*1.11,-.003,3.339),(x*1.09,.005,3.297),(x,.027,3.31)],metal,root,.0095)
    return skin

def model(key,phase=0):
    wave=math.cos(phase); lift=math.sin(phase); bob=-.025*math.cos(phase*2)
    root=bpy.data.objects.new('Runway model',None); bpy.context.collection.objects.link(root)
    root.location=(.64,-3.36,0); root.rotation_euler[2]=math.radians(59+lift*2)
    outfits={
      'smoke': ((.031,.023,.047),(.17,.117,.23),(.27,.126,.077)),
      'salt': ((.20,.23,.28),(.49,.54,.58),(.32,.167,.112)),
      'lacquer': ((.072,.013,.024),(.36,.047,.062),(.33,.175,.108)),
      'silk': ((.19,.107,.064),(.49,.30,.14),(.28,.13,.088)),
      'chrome': ((.032,.064,.068),(.18,.26,.29),(.27,.126,.077)),
      'clay': ((.10,.039,.027),(.32,.102,.047),(.33,.175,.108)),
      'glass': ((.021,.076,.055),(.101,.25,.17),(.32,.167,.112)),
      'ash': ((.054,.06,.073),(.21,.24,.31),(.27,.126,.077)),
      'velvet': ((.076,.025,.055),(.28,.058,.17),(.33,.175,.108)),
    }
    coatcol,accent,tint=outfits[key]; dark=tuple(v*.49 for v in coatcol)
    coat=surface('Heavy coated twill',coatcol,.39,.24); texture(coat,coatcol,98,.34,.36,.02)
    p=coat.node_tree.nodes.get('Principled BSDF'); p.inputs['Coat Weight'].default_value=.23; p.inputs['Sheen Weight'].default_value=.43
    lap=surface('Satin bound lapel',accent,.37,.33); texture(lap,accent,118,.19,.22,.02)
    lining=surface('Silk facing',tuple(v*.25 for v in accent),.34,.36); texture(lining,tuple(v*.25 for v in accent),88,.31,.29,.015)
    pants=surface('Pressed trousers',dark,.57,.16); texture(pants,dark,103,.32,.44,.021)
    leather=surface('Polished boot leather',(.024,.016,.03),.29,.25); texture(leather,(.025,.017,.031),44,.22,.29,.025)
    metal=surface('Gunmetal hardware',(.27,.23,.32),.33,.7)
    skin=head(root,bob,tint)
    shirt=[(1.73+bob,0,0,.28,.20),(1.92+bob,0,0,.294,.205),(2.4+bob,.01,0,.255,.184),(2.7+bob,0,0,.31,.238),(2.91+bob,0,0,.349,.227),(3.02+bob,0,0,.212,.155),(3.15+bob,0,.004,.132,.122)]
    garment('High neck shirt',shirt,lining,root,[.001]*len(shirt),[.011]*len(shirt))
    hem=1.05+(.10 if key in ('lacquer','chrome') else 0)
    base=[(hem+bob,-.04,.33+.08*lift,.575,.46),(hem+.16+bob,-.03,.29+.085*lift,.56,.43),(1.53+bob,-.02,.21+.1*lift,.51,.392),(1.87+bob,0,.12+.049*lift,.42,.313),(2.15+bob,.013,.038,.366,.263),(2.44+bob,.010,.002,.324,.236),(2.66+bob,.005,-.01,.388,.284),(2.94+bob,-.012,-.017,.462,.274),(3.02+bob,-.02,-.004,.479,.229),(3.075+bob,-.013,.002,.34,.186),(3.13+bob,0,.011,.167,.145)]
    _,rings=garment('Long open tailored coat',base,coat,root,[.65,.57,.5,.38,.31,.22,.39,.48,.56,.66,.77],[.11,.102,.084,.065,.04,.020,.025,.023,.014,.01,.008],phase)
    for side,j in [(-1,0),(1,-1)]:
        points=[ring[j] for ring in rings]; line('Lapel and coat piping',points,lap,root,.0152)
        lapvs=[]
        for i,r in enumerate(rings[4:]):
            e=r[j]; edge=[r[4],r[-5]][side==1]
            lapvs.extend([e, (edge[0]+side*.016,edge[1]-.018,edge[2]+(.018*i if i<5 else -.032))])
        seamed(mesh('Folded waterfall lapel',lapvs,[(i,i+1,i+3,i+2) for i in range(0,len(lapvs)-2,2)],lap,True,root),1,.019)
        for z in [2.38,2.51,2.64]:
            if side==1: ellipsoid('Silver closures',(side*.173,-.237,z+bob),(.032,.014,.032),metal,root)
        line('Welt pocket',[(side*.305,-.16,2.14+bob),(side*.341,-.15,2.008+bob),(side*.361,-.12,1.95+bob)],lap,root,.018)
    for side in [-1,1]:
        ang=phase+(math.pi if side>0 else 0)
        push=math.cos(ang); step=math.sin(ang)
        yh=push*.63; footlift=max(0.,step)*.22
        knee=(side*.17,yh*.59-.078,1.075+bob+footlift*.49)
        ankle=(side*.14,yh,.228+footlift)
        tube('Trouser leg', [((side*.157,.015,2.03+bob),.227,.242),((side*.175,-.017,1.81+bob),.216,.218),((side*.188,yh*.31-.057,1.53+bob),.186,.187),(knee,.145,.157),((side*.161,yh*.84-.026,.71+footlift*.70),.140,.139),((side*.14,yh*.975,.40+footlift),.129,.138),(ankle,.125,.13)],pants,root,.125)
        boot=[]
        for z,scale,cy in [(0.01,.94,-.099),(.043,1,-.099),(.093,1.02,-.12),(.16,.96,-.10),(.225,.78,-.028),(.317,.7,.011),(.37,.677,.023)]:
            ring=[]
            for i in range(32):
                a=i*TAU/32; toe=max(0,-math.cos(a));
                boxty=math.copysign(abs(math.sin(a))**.83,math.sin(a))
                ring.append((ankle[0]+.171*scale*boxty*(1+.07*toe),ankle[1]+cy+math.cos(a)*(.22 if z<.19 else .176)*scale,z+footlift+.13*max(0,push*.57)*toe))
            boot.append(ring)
        seamed(path_mesh('Square toe runway boot',boot,leather,root),1)
        path_mesh('Stacked leather sole',boot[:2],pants,root)
        h = -.29*push
        elbow=(side*.506,h*.51+.054,2.50+bob)
        wrist=(side*.58,h+.025,1.947+bob+.045*abs(push))
        tube('Structured coat sleeve', [((side*.349,0,2.96+bob),.157,.20),((side*.445,.005,2.925+bob),.187,.216),((side*.488,h*.23+.014,2.74+bob),.166,.183),(elbow,.142,.149),((side*.545,h*.79+.045,2.245+bob),.124,.121),((side*.568,h*.945+.031,2.026+bob),.110,.103),(wrist,.113,.101)],coat,root,.158)
        a=(wrist[0],wrist[1],wrist[2]-.056)
        tube('Cuff binding',[(wrist,.119,.109),(a,.109,.102)],lap,root)
        hand=(wrist[0]+side*.005,wrist[1]-.022,wrist[2]-.167)
        ob=ellipsoid('Relaxed hand', hand,(.086,.058,.147),skin,root); ob.rotation_euler=(.17*push,-.11*side,0)
        ellipsoid('Thumb',(hand[0]-side*.065,hand[1]-.032,hand[2]+.018),(.035,.034,.075),skin,root)
        ellipsoid('Cuff fastening',(wrist[0]+side*.104,wrist[1]-.04,wrist[2]+.063),(.021,.034,.033),metal,root)
    return root

def render_room(key):
    width = 1600 if key=='smoke' else 1280
    s=setup(key,width,width//2)
    room(key)
    s.render.filepath=str(OUT/f'{key}.png'); bpy.ops.render.render(write_still=True)

def render_model(key,frames=1):
    s=setup(key,1320 if key=='smoke' else 1000,660 if key=='smoke' else 500,actor=True)
    # Fixed render gate, saved in render metadata for composition in the browser.
    s.render.use_border=True; s.render.use_crop_to_border=True
    s.render.border_min_x=.42; s.render.border_max_x=.62; s.render.border_min_y=.15; s.render.border_max_y=.69
    for i in range(frames):
        model(key,TAU*i/frames)
        s.render.filepath=str(OUT/f'{key}-model-{i:02}.png'); bpy.ops.render.render(write_still=True)
        objs=[x for x in s.objects if x.name=='Runway model' or x.parent]
        for x in objs: bpy.data.objects.remove(x,do_unlink=True)

if __name__ == '__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    kind=args.pop(0)
    for key in args or MATERIALS:
        if kind=='room': render_room(key)
        else: render_model(key, 16 if key=='smoke' else 12)
