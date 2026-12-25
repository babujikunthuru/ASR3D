"""blender -b Paderu.blend -P render_views.py -- <scale%> <samples> [camera numbers]"""
import bpy,sys,os,time
a=sys.argv[sys.argv.index("--")+1:]; sc=bpy.context.scene; sc.render.resolution_percentage=int(a[0]); sc.eevee.taa_render_samples=int(a[1])
out=os.path.join(os.path.dirname(bpy.data.filepath),"renders"); L=[o for o in bpy.data.objects if o.name.startswith("Billboard - ")]
for c in sorted((o for o in bpy.data.objects if o.type=="CAMERA" and o.name.startswith("Cam ")),key=lambda o:o.name):
    if len(a)>2 and c.name.split()[1] not in a[2:]: continue
    t=time.time(); sc.camera=c
    for o in L:                                   # labels face whichever camera is rendering
        o.constraints[0].target=c
        for f in o.animation_data.drivers: f.driver.variables[0].targets[1].id=c
    sc.render.filepath=os.path.join(out,c.name+".png"); bpy.ops.render.render(write_still=True); print("RENDERED",c.name,round(time.time()-t,1),"s",flush=True)
