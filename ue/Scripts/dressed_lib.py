"""Shared helpers for the dressed street (editor Python): Megascans surfaces projected in world space, facades with cut-in
windows, rubble, wires. Coordinates here run along X; the wall's outward normal is on Y. See BUILD_PLAN section 7."""
import math
import random
import unreal

DIR = "/Game/World/Dressed"
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
CUBE = unreal.load_asset("/Engine/BasicShapes/Cube")
CYL = unreal.load_asset("/Engine/BasicShapes/Cylinder")
SPHERE = unreal.load_asset("/Engine/BasicShapes/Sphere")
MS = "/Game/Fab/Megascans/"
GRASS = [unreal.load_asset(f"{MS}Plants/Dry_Grass_tbbqejqr/Medium/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_Var{v}") for v in "ABCDE"]
SHRUB = [unreal.load_asset(f"{MS}Plants/Dead_Shrubs_vdknafgha/Raw/vdknafgha_tier_0/StaticMeshes/SM_vdknafgha_Var{v}") for v in "ABCD"]
RNG = random.Random(1968)
SURF = {    # name: (folder, id, resolution, cm per tile, tint)
    "rough": ("Rough_Concrete_Wall_ugtmdgvew/High/ugtmdgvew_tier_1", "ugtmdgvew", "4K", 400, 0.85),
    "paint": ("Painted_Concrete_Wall_ugkkedvlw/Medium/ugkkedvlw_tier_2", "ugkkedvlw", "2K", 320, 0.5),
    "block": ("Concrete_Block_Wall_ugsifevlw/High/ugsifevlw_tier_1", "ugsifevlw", "4K", 220, 0.9),
    "cinder": ("Cinder_Blocks_Wall_tbzqcdsr/Medium/tbzqcdsr_tier_2", "tbzqcdsr", "2K", 220, 0.9),
    "old": ("Old_Concrete_rm4kshp0/High/rm4kshp0_tier_1", "rm4kshp0", "4K", 300, 1.0),
    "broken": ("Old_Concrete_rm4kshp0/High/rm4kshp0_tier_1", "rm4kshp0", "4K", 110, 2.4),
    "asphalt": ("Cracked_Asphalt_vi4hcfo/High/vi4hcfo_tier_1", "vi4hcfo", "4K", 320, 1.6),
    "pave": ("Dirty_Concrete_Floor_ue4idgdlw/Medium/ue4idgdlw_tier_2", "ue4idgdlw", "2K", 260, 0.8),
    "gravel": ("Gravel_Ground_vi0maebg/High/vi0maebg_tier_1", "vi0maebg", "4K", 90, 0.8),      # roof chippings, seen from a metre
    "dirt": ("Dirt_Ground_xdhhdgq/High/xdhhdgq_tier_1", "xdhhdgq", "4K", 320, 1.25),
    "rust": ("Rusty_Painted_Metal_Sheet_tj2xahsbw/High/tj2xahsbw_tier_1", "tj2xahsbw", "4K", 110, 0.55),
}


def tex(name):
    folder, sid, res, _, _ = SURF[name]
    return [unreal.load_asset(f"{MS}Surfaces/{folder}/Textures/T_{sid}_{res}_{c}") for c in ("B", "N", "ORM")]


def expr(m, cls, x, y, **props):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def custom(m, x, y, code, out, inputs):
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("output_type", out)
    rows = []
    for name, _ in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        rows.append(i)
    c.set_editor_property("inputs", rows)
    for name, src in inputs:
        MEL.connect_material_expressions(src, "", c, name)
    return c


def world_material():
    """Megascans on stretched cubes: UVs from world position, plus two large grime layers to break the tiling."""
    path = DIR + "/M_WorldPBR"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset("M_WorldPBR", DIR, unreal.Material, unreal.MaterialFactoryNew())
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -1800, 0)
    nor = expr(m, unreal.MaterialExpressionVertexNormalWS, -1800, 150)
    size = expr(m, unreal.MaterialExpressionScalarParameter, -1800, 300, parameter_name="Size", default_value=260.0)
    tint = expr(m, unreal.MaterialExpressionScalarParameter, -700, 500, parameter_name="Tint", default_value=1.0)
    g1s = expr(m, unreal.MaterialExpressionConstant, -1800, 450, r=1370.0)
    g2s = expr(m, unreal.MaterialExpressionConstant, -1800, 550, r=3910.0)
    uv = "float3 a = abs(N); float2 t = (a.z > a.x && a.z > a.y) ? P.xy : (a.x > a.y ? P.yz : P.xz); return t / S;"
    f2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
    uv0 = custom(m, -1500, 0, uv, f2, [("P", pos), ("N", nor), ("S", size)])
    uv1 = custom(m, -1500, 300, uv, f2, [("P", pos), ("N", nor), ("S", g1s)])
    uv2 = custom(m, -1500, 500, uv, f2, [("P", pos), ("N", nor), ("S", g2s)])
    b, n, o = tex("rough")
    orm = (unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
           if o.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_MASKS
           else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    grime = tex("old")[0]
    p2d = unreal.MaterialExpressionTextureSampleParameter2D
    col = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    sb = expr(m, p2d, -1200, -300, parameter_name="BC", texture=b, sampler_type=col)
    sn = expr(m, p2d, -1200, 0, parameter_name="N", texture=n, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    so = expr(m, p2d, -1200, 250, parameter_name="ORM", texture=o, sampler_type=orm)
    g1 = expr(m, p2d, -1200, 500, parameter_name="G1", texture=grime, sampler_type=col)
    g2 = expr(m, p2d, -1200, 750, parameter_name="G2", texture=grime, sampler_type=col)
    for s, u in ((sb, uv0), (sn, uv0), (so, uv0), (g1, uv1), (g2, uv2)):
        MEL.connect_material_expressions(u, "", s, "UVs")
    mix = ("float a = dot(G1.rgb, float3(.33,.33,.33)); float b = dot(G2.rgb, float3(.33,.33,.33));"
           "float h = saturate(P.z / 240.0);"
           "float k = lerp(0.6, 1.3, saturate((a - 0.12) * 2.4)) * lerp(0.72, 1.18, saturate((b - 0.12) * 2.4)) * lerp(0.74, 1.0, h);"
           "return A.rgb * k * T;")
    mx = custom(m, -600, -200, mix, unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                [("A", sb), ("G1", g1), ("G2", g2), ("P", pos), ("T", tint)])
    MEL.connect_material_property(mx, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(sn, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(so, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(so, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def plain(name, rgb, rough, spec, skinned=False):
    path = f"{DIR}/{name}"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", skinned)    # else -game shows the checker material on figures (S3)
    base = expr(m, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(*rgb, 1))
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(expr(m, unreal.MaterialExpressionConstant, -400, 200, r=rough), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(expr(m, unreal.MaterialExpressionConstant, -400, 300, r=spec), "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def materials():
    if not EAL.does_directory_exist(DIR):
        EAL.make_directory(DIR)
    parent = world_material()
    out = {}
    for name, (_, _, _, size, tint) in SURF.items():
        path = f"{DIR}/MI_{name}"
        mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if not mi:
            mi = tools.create_asset(f"MI_{name}", DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        b, n, o = tex(name)
        MEL.set_material_instance_texture_parameter_value(mi, "BC", b)
        MEL.set_material_instance_texture_parameter_value(mi, "N", n)
        MEL.set_material_instance_texture_parameter_value(mi, "ORM", o)
        MEL.set_material_instance_scalar_parameter_value(mi, "Size", float(size))
        MEL.set_material_instance_scalar_parameter_value(mi, "Tint", float(tint))
        EAL.save_loaded_asset(mi)
        out[name] = mi
    out["glass"] = plain("M_GlassDirty", (0.018, 0.018, 0.018), 0.42, 0.22)
    out["dark"] = plain("M_Dark", (0.012, 0.012, 0.012), 1.0, 0.1)
    out["curtain"] = plain("M_Curtain", (0.42, 0.40, 0.36), 0.95, 0.2)
    out["frame"] = plain("M_FrameDull", (0.11, 0.105, 0.10), 0.8, 0.3)
    out["board"] = plain("M_Board", (0.05, 0.05, 0.05), 0.7, 0.3)
    out["wire"] = plain("M_Wire", (0.015, 0.015, 0.015), 0.6, 0.3)
    out["steel"] = plain("M_Helmet", (0.05, 0.052, 0.045), 0.55, 0.4)
    return out


def place(mesh, mat, center, scale, pitch=0.0, yaw=0.0, roll=0.0):
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*center), unreal.Rotator(roll, pitch, yaw))
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    if mat:
        c.set_material(0, mat)
    a.set_actor_scale3d(unreal.Vector(*scale))
    return a


def box(mat, center, size, pitch=0.0, yaw=0.0, roll=0.0):
    return place(CUBE, mat, center, (size[0] / 100.0, size[1] / 100.0, size[2] / 100.0), pitch, yaw, roll)


def rod(mat, a, b, dia):
    """A thin cylinder from point a to point b."""
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    return place(CYL, mat, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2), (dia / 100.0, dia / 100.0, length / 100.0),
                 pitch=-math.degrees(math.atan2(math.hypot(dx, dy), dz)), yaw=math.degrees(math.atan2(dy, dx)))


def wbox(mat, along, out_, z, l_along, l_out, l_z, yaw=0.0):
    """A box in wall terms: along the street (X), out from the wall (Y)."""
    return box(mat, (along, out_, z), (l_along, l_out, l_z), yaw=yaw)


def sign(yw, n, xc, z, text, world):
    """Lettering on a board. n is the wall's outward Y; the viewer in the street reads it left to right."""
    half = len(text) * world * 0.28
    a = eas.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(xc - n * half, yw + n * 8, z), unreal.Rotator(0, 0, 90 if n > 0 else -90))
    c = a.get_component_by_class(unreal.TextRenderComponent)
    c.set_text(text)
    c.set_world_size(world)
    c.set_text_render_color(unreal.Color(r=112, g=110, b=104, a=255))


def window(M, yw, n, x0, x1, z0, z1, t):
    """Opening x0..x1, z0..z1 in a wall of thickness t, outer face at yw, outward normal n on Y."""
    w, h, xc, zc = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    wbox(M["dark"], xc, yw - n * (t + 45), zc, w + 10, 6, h + 10)
    r = RNG.random()
    if r < 0.18:        # blown out: no glass, a stub of frame
        wbox(M["rust"], x0 + 4, yw - n * 20, zc, 7, 7, h)
        wbox(M["rust"], xc, yw - n * 20, z0 + 4, w, 7, 7)
        return
    if r < 0.30:        # steel shutter pulled across
        wbox(M["rust"], xc, yw - n * 14, zc, w, 4, h)
        for k in range(1, 7):
            wbox(M["rust"], xc, yw - n * 11, z0 + k * h / 7, w, 3, 2.5)
        return
    if r < 0.42:        # curtain behind the glass
        wbox(M["curtain"], xc - w * RNG.uniform(0.12, 0.3), yw - n * 30, zc, w * 0.55, 3, h)
    wbox(M["glass"], xc, yw - n * 22, zc, w, 1.2, h, yaw=RNG.uniform(-0.7, 0.7))
    for x in (x0 + 3, xc, x1 - 3):
        wbox(M["frame"], x, yw - n * 20, zc, 6, 6, h)
    for z in (z0 + 3, z0 + h * 0.66, z1 - 3):
        wbox(M["frame"], xc, yw - n * 20, z, w, 6, 5)


def facade(M, mat, yw, n, x0, x1, h, bay=340, shops=("shut", "dark"), balconies=False, depth=1400, parapet=True):
    """A street front: ground floor of shutters, doors and shop glass, upper floors of cut-in windows, a solid core behind.
    The roof deck sits at 400 + floors * 330. parapet=False leaves a low kerb, so a camera on the roof sees the street."""
    t, ground, floor_h, win_w, win_h, sill = 40, 400, 330, 135, 190, 90
    count = max(1, int((x1 - x0) // bay))
    bay = (x1 - x0) / count
    pier = bay - win_w
    floors = int((h - ground) // floor_h)
    def wall(xc, lx, zc, lz):
        wbox(mat, xc, yw - n * t / 2, zc, lx, t, lz)
    wall((x0 + x1) / 2, x1 - x0, ground - 35, 70)
    for i in range(count):
        xb = x0 + i * bay
        wall(xb + 40, 80, 165, 330)
        op0, op1 = xb + 80, xb + bay
        kind = shops[i % len(shops)]
        xc = (op0 + op1) / 2
        if kind == "shut":
            wbox(M["rust"], xc, yw - n * 16, 165, op1 - op0, 4, 330)
            for k in range(1, 16):
                wbox(M["rust"], xc, yw - n * 13, k * 22, op1 - op0, 3, 3)
            wbox(M["rust"], xc, yw - n * 10, 322, op1 - op0, 16, 16)
        elif kind == "dark":
            wbox(M["dark"], xc, yw - n * (t + 45), 165, op1 - op0, 6, 330)
            wbox(M["rust"], op0 + 5, yw - n * 18, 165, 8, 8, 330)
        else:               # shop glass and a stall riser
            wbox(M["dark"], xc, yw - n * (t + 45), 165, op1 - op0, 6, 330)
            wbox(mat, xc, yw - n * 18, 40, op1 - op0, 24, 80)
            wbox(M["glass"], xc, yw - n * 22, 205, op1 - op0, 1.2, 250)
            wbox(M["frame"], xc, yw - n * 18, 205, 6, 6, 250)
            wbox(M["frame"], xc, yw - n * 18, 82, op1 - op0, 6, 6)
    wall(x1 - 15, 30, 165, 330)
    for f in range(floors):
        z0 = ground + f * floor_h
        wall((x0 + x1) / 2, x1 - x0, z0 + sill / 2, sill)
        wall((x0 + x1) / 2, x1 - x0, z0 + sill + win_h + (floor_h - sill - win_h) / 2, floor_h - sill - win_h)
        for i in range(count):
            xb = x0 + i * bay
            wall(xb + pier / 4, pier / 2, z0 + sill + win_h / 2, win_h)
            wall(xb + bay - pier / 4, pier / 2, z0 + sill + win_h / 2, win_h)
            w0, w1 = xb + pier / 2, xb + bay - pier / 2
            window(M, yw, n, w0, w1, z0 + sill, z0 + sill + win_h, t)
            wbox(mat, (w0 + w1) / 2, yw + n * 4, z0 + sill - 4, win_w + 18, 14, 8)
            wbox(mat, (w0 + w1) / 2, yw + n * 2, z0 + sill + win_h + 6, win_w + 12, 8, 12)
            if balconies and RNG.random() < 0.3:
                z = z0 + 2
                wbox(M["old"], (w0 + w1) / 2, yw + n * 55, z, win_w + 70, 110, 12)
                for k in range(8):
                    x = w0 - 30 + k * (win_w + 60) / 7
                    rod(M["rust"], (x, yw + n * 106, z + 6), (x, yw + n * 106, z + 96), 2.5)
                rod(M["rust"], (w0 - 30, yw + n * 106, z + 96), (w1 + 30, yw + n * 106, z + 96), 4)
    # solid core behind the rooms; parapet, cornice and deck
    wbox(mat, (x0 + x1) / 2, yw - n * (t + 48 + depth / 2), h / 2, x1 - x0, depth, h)
    # a downpipe at each end, the gable's one feature
    for xe, s in ((x0, -1), (x1, 1)):
        rod(M["rust"], (xe + s * 7, yw - n * 70, 0), (xe + s * 7, yw - n * 70, h - 20), 9)
    top = ground + floors * floor_h
    if parapet:
        wbox(mat, (x0 + x1) / 2, yw - n * 16, top + 35, x1 - x0, 32, 70)
    wbox(M["old" if parapet else "pave"], (x0 + x1) / 2, yw + n * 4, top + (76 if parapet else 7), x1 - x0 + 10, 46, 14)
    wbox(M["gravel"], (x0 + x1) / 2, yw - n * 400, top + 1, x1 - x0, 760, 4)     # tar and gravel; a camera stands on it
    for _ in range(3):
        x = RNG.uniform(x0 + 200, x1 - 200)
        place(CYL, M["rust"], (x, yw - n * RNG.uniform(250, 600), top + 90), (1.1, 1.1, 1.7))
        rod(M["rust"], (x + 120, yw - n * 300, top), (x + 120, yw - n * 300, top + 320), 3)


def rubble_pile(M, x, y, r, n=14):
    """Broken slabs and loose brick, some rebar left sticking out."""
    def spot():
        return x + RNG.uniform(-r, r), y + RNG.uniform(-r, r)
    for _ in range(n):
        px, py = spot()
        box(M["broken"], (px, py, RNG.uniform(4, 30)), (RNG.uniform(18, 85), RNG.uniform(12, 55), RNG.uniform(6, 22)),
            pitch=RNG.uniform(-35, 35), yaw=RNG.uniform(0, 180), roll=RNG.uniform(-35, 35))
    for _ in range(n * 2):
        px, py = spot()
        box(M["block"], (px, py, RNG.uniform(3, 34)), (22, 10, 7), pitch=RNG.uniform(-50, 50), yaw=RNG.uniform(0, 180), roll=RNG.uniform(-50, 50))
    for _ in range(n // 4):
        px, py = spot()
        rod(M["rust"], (px, py, 8), (px + RNG.uniform(-40, 40), py + RNG.uniform(-40, 40), RNG.uniform(30, 70)), 1.4)


def weeds(x0, x1, y0, y1, clumps, z=2):
    """Clumps of 1-4 tufts, so a run of weeds doesn't read as a row."""
    for _ in range(clumps):
        cx, cy = RNG.uniform(x0, x1), RNG.uniform(y0, y1)
        for _ in range(RNG.randint(1, 4)):
            s = RNG.uniform(0.4, 1.0)
            place(RNG.choice(GRASS), None, (cx + RNG.uniform(-30, 30), cy + RNG.uniform(-6, 6), z), (s, s, s), yaw=RNG.uniform(0, 360))


def shrubs(x0, x1, y0, y1, n):
    for _ in range(n):
        s = RNG.uniform(0.6, 1.1)
        place(RNG.choice(SHRUB), None, (RNG.uniform(x0, x1), RNG.uniform(y0, y1), 0), (s, s, s), yaw=RNG.uniform(0, 360))


def wires(M, poles):
    """Five sagging lines between each pair of poles, on the crossarm's two levels."""
    for (ax, ay), (bx, by) in zip(poles, poles[1:]):
        for dy, dz in ((-115, 935), (-60, 935), (30, 935), (-90, 875), (10, 875)):
            pts = []
            for i in range(9):
                f = i / 8.0
                pts.append((ax + (bx - ax) * f, ay + dy, dz - 110.0 * (1 - (2 * f - 1) ** 2)))
            for p, q in zip(pts, pts[1:]):
                rod(M["wire"], p, q, 1.6)


def pole(M, x, y):
    rod(M["old"], (x, y, 0), (x + RNG.uniform(-8, 8), y + RNG.uniform(-8, 8), 980), 22)
    box(M["old"], (x, y - 40, 930), (10, 180, 12))
    box(M["old"], (x, y - 40, 870), (8, 130, 10))
    place(CYL, M["rust"], (x + 12, y - 55, 800), (0.34, 0.34, 0.75))


def lights(sun_pitch, sun_yaw, sun_lux=4.8, sky=3.4):
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.Rotator(0, sun_pitch, sun_yaw))
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", sun_lux)
    sc.set_editor_property("atmosphere_sun_light", True)
    sc.set_editor_property("dynamic_shadow_distance_movable_light", 9000.0)
    sc.set_editor_property("dynamic_shadow_cascades", 4)
    sc.set_editor_property("contact_shadow_length", 0.03)
    # Fill from the ground: there is no GI (Lumen stays off), and without it shadows crush and swallow the surfaces.
    bounce = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 200), unreal.Rotator(0, 18.0, sun_yaw + 170.0))
    bc = bounce.get_component_by_class(unreal.DirectionalLightComponent)
    bc.set_mobility(unreal.ComponentMobility.MOVABLE)
    bc.set_editor_property("intensity", 0.55)
    bc.set_editor_property("cast_shadows", False)
    bc.set_editor_property("atmosphere_sun_light", False)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    skylight = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    kc = skylight.get_component_by_class(unreal.SkyLightComponent)
    kc.set_mobility(unreal.ComponentMobility.MOVABLE)
    kc.set_editor_property("real_time_capture", True)
    kc.set_editor_property("intensity", sky)
    kc.set_editor_property("occlusion_max_distance", 700.0)
    kc.set_editor_property("min_occlusion", 0.06)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.012)
    fc.set_editor_property("fog_height_falloff", 0.3)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.52, 0.48, 1))
