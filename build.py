# Blender. Откройте в текстовом редакторе Blender и нажмите Alt+P.
# Повторный запуск создаёт ещё один дом. Остальные объекты сохраняются.
import bpy
import bmesh
from mathutils import Vector
from math import atan

FLOWERS = True       # ящик на фасаде
GLOW = 0.85          # 0 отключает свечение
VIEW = True          # показать дом в объёмном виде с цветами материалов

if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT')
bm = bmesh.new()
palette = []

def color(name, rgb, light=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    # Имя узла может быть переведено в настройках Blender.
    nodes = m.node_tree.nodes
    shader = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if shader is None:
        shader = nodes.new('ShaderNodeBsdfPrincipled')
        output = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if output is None:
            output = nodes.new('ShaderNodeOutputMaterial')
        m.node_tree.links.new(shader.outputs[0], output.inputs[0])
    shader.inputs['Base Color'].default_value = m.diffuse_color
    shader.inputs['Roughness'].default_value = .73
    if light:
        socket = shader.inputs.get('Emission Color')
        if socket is None:
            socket = shader.inputs['Emission']
        socket.default_value = m.diffuse_color
        shader.inputs['Emission Strength'].default_value = light * GLOW
    palette.append(m)
    return len(palette)-1

wall = color('Панели', (.36,.29,.42))
joint = color('Стыки', (.09,.066,.11))
dark = color('Тёмная рама', (.082,.039,.055))
white = color('Светлая рама', (.69,.66,.75))
grey = color('Откос без краски', (.48,.47,.46))
amber = color('Тёплый свет', (1,.45,.15), 1.6)
pink = color('Розовый свет', (.95,.045,.54), 1.25)
blue = color('Балкон', (.16,.64,1), 1.5)
cold = color('Небо', (.36,.47,.88), .48)
off = color('Тёмное стекло', (.044,.052,.11))
metal = color('Козырёк', (.225,.085,.075))
box = color('Терракота', (.47,.127,.069))
green = [color('Листва', c) for c in [(.08,.25,.12),(.18,.37,.115),(.045,.16,.09)]]

# Куб и равномерное подразделение. В каждой четверти стены 32 х 32 клетки.
bmesh.ops.create_cube(bm, size=2)
bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=63, use_grid_fill=True)
for v in bm.verts:
    x,y,z = (round((p+1)*32) for p in v.co)
    def seam(i):
        return {31:31.78, 33:32.22}.get(i,i)
    v.co = ((seam(x)-32)*.1,(y-32)*.1,seam(z)*.1)
bm.normal_update()
front, right = {}, {}
for f in bm.faces:
    x,y,z = f.calc_center_median()
    i,j,k = int(x*10+32),int(y*10+32),int(z*10)
    if f.normal.y < -.99:
        front[i,k] = f
    if f.normal.x > .99:
        right[j,k] = f
    if abs(f.normal.z)<.1 and (k<2 or k in (31,32) or
                               (abs(f.normal.y)>.9 and i in (31,32))):
        f.material_index = joint

def rect(grid,x,z,w,h):
    return {(i,j):grid[x+i,z+j] for i in range(w) for j in range(h)}

def push(grid, delta, side):
    # Аналог E для выделенного прямоугольника. Сохраняем индексы новых граней.
    faces = list(grid.values())
    edges = {e for f in faces for e in f.edges}
    centers = {tuple(round(c,4) for c in f.calc_center_median()):key
               for key,f in grid.items()}
    geom = bmesh.ops.extrude_face_region(bm,geom=faces+list(edges))['geom']
    verts = [v for v in geom if isinstance(v,bmesh.types.BMVert)]
    top = {centers[tuple(round(c,4) for c in f.calc_center_median())]:f
           for f in geom if isinstance(f,bmesh.types.BMFace)}
    for f in {f for v in verts for f in v.link_faces} - set(top.values()):
        f.material_index = side
    bmesh.ops.translate(bm,verts=verts,vec=Vector(delta))
    return top

def window(grid, x,z,w,h, bars,frame,glass, transom=None, balcony=False):
    area = rect(grid,x,z,w,h)
    axis = Vector((1,0,0) if grid is right else (0,-1,0))
    if balcony:
        # Три выдавливания образуют стойки и боковые стёкла.
        for length in (.09,.79,.09):
            area = push(area,axis*length,frame)
            if length > .5:
                for (i,j),f in area.items():
                    if i in (0,w-1) and 6<=j<h-1:
                        for e in f.edges:
                            for s in e.link_faces:
                                if abs(s.calc_center_median().y+3.685)<.01:
                                    s.material_index = glass
    else:
        area = push(area,axis*.085,frame)
    for (i,j),f in area.items():
        f.material_index = wall if balcony and j<5 else frame
    # Углубляем каждое стекло отдельно. Часть откосов оставляем серыми.
    for a,b in zip([0]+bars,bars+[w-1]):
        levels = [5 if balcony else 0,h-1]
        if transom and b==w-1:
            levels.insert(1,transom)
        for low,high in zip(levels,levels[1:]):
            pane = rect(area,a+1,low+1,b-a-1,high-low-1)
            pane = push(pane,-axis*(.045 if balcony else .137),
                        grey if a==0 or frame==white or low>5 else frame)
            for f in pane.values():
                f.material_index = glass

window(front,3,8,24,16,[8,15],dark,amber,10)
window(front,41,7,16,15,[10],dark,pink,9)
window(front,38,40,17,16,[10],white,amber,10)
window(right,21,7,25,15,[7,16],metal,off)
window(right,19,40,25,16,[8,16],white,cold)
window(front,4,38,25,17,[6,13,18],dark,blue,balcony=True)

# Простые детали в том же редактируемом меше.
def plank(center,size,mat,tilt=0,taper=0):
    from mathutils import Matrix
    vs = bmesh.ops.create_cube(bm,size=1)['verts']
    for v in vs:
        x,y,z = v.co
        scale = 1+taper*z
        v.co = Vector(center)+Matrix.Rotation(tilt,3,'X') @ Vector(
            (x*size[0]*scale,y*size[1]*scale,z*size[2]))
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat

angle = atan(.43)
plank((-1.65,-3.74,5.69),(2.68,1.29,.07),metal,angle)
for n,dx in enumerate([0,.03,-.015,.045,.01,-.04,.025,0,.04,0]):
    plank((-2.93+n*.283+dx,-3.76,5.738),(.042+.008*(n%3),1.28+.025*(n%4),.054),dark,angle)
plank((-1.65,-4.31,5.442),(2.7,.07,.075),dark)
plank((-1.65,-4.21,4.32),(2.78,.145,.093),dark)
for x in (-2.97,-.34):
    plank((x,-3.72,4.32),(.096,1.12,.095),dark)

if FLOWERS:
    plank((1.56,-3.48,.77),(1.75,.52,.38),box,taper=.21)
    plank((1.56,-3.48,.96),(1.99,.61,.08),metal)
# Небольшие сдвиги целых участков сетки, без шума на отдельных вершинах.
for v in bm.verts:
    x,y,z = v.co
    if y < -2.98 and abs(x)<3.05:
        if x < 0 and 3.6 < z < 6.2:
            if y < -3.201:
                v.co.x += .035*(z-4.6)
                v.co.z -= .027*(x+1.55)
        elif .4 < x < 2.8 and 3.8 < z < 5.8:
            v.co.x -= .032*(z-4.8)
            v.co.z += .025*(x-1.45)
        elif x < -.25 and .6 < z < 2.6:
            v.co.z -= .019*(x+1.7)
            if -1.85 < x < -1.45:
                v.co.x += .042*(z-1.6)
        elif .4 < x < 2.8 and .4 < z < 2.4:
            if y < -3.3:
                v.co.x += .045
                v.co.z += .032*(x-1.6)
            else:
                v.co.x += .025*(z-1.4)
    if x > 3 and abs(y)<1.6 and 3.8 < z < 5.8:
        v.co.z += .02*y

if FLOWERS:
    # Каждый кустик — один гладкий шар.
    for n,(x,r) in enumerate([( .86,.195),(1.22,.23),(1.59,.19),(1.94,.21),(2.29,.225)]):
        vs = bmesh.ops.create_uvsphere(bm,u_segments=24,v_segments=16,radius=r)['verts']
        for v in vs:
            v.co += Vector((x,-3.49+.035*(n%2),.965+.62*r+.032*(x-1.6)))
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = green[n%3]
            f.smooth = True

bm.normal_update()
mesh = bpy.data.meshes.new('Дом • сетка')
for material in palette:
    mesh.materials.append(material)
bm.to_mesh(mesh)
bm.free()
mesh.update()
house = bpy.data.objects.new('Дом с балконом',mesh)
bpy.context.scene.collection.objects.link(house)
house.select_set(True)
bpy.context.view_layer.objects.active = house
if VIEW and bpy.context.screen:
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'SOLID'
            space.shading.color_type = 'MATERIAL'
            view = space.region_3d
            view.view_location = (0,-.25,3.15)
            view.view_rotation = Vector((-6,10,-2.45)).to_track_quat('-Z','Y')
            view.view_perspective = 'ORTHO'
            view.view_distance = 15
