"""Shared helpers for the dressed street (editor Python): Megascans surfaces projected in world space, facades with cut-in
windows, rubble, wires. Coordinates here run along X; the wall's outward normal is on Y. See BUILD_PLAN section 7."""
import math
import os
import random
import struct
import unreal
import zlib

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
WALKER = unreal.load_class(None, "/Script/StringerWorld.StringerLookWalker")
# Offsets on the head bone: X runs up the skull, -Y toward the nape. The sphere's widest line sits at the brow.
HELMET_OFFSET = unreal.Transform(unreal.Vector(19.0, -1.5, 0.0), unreal.Rotator(0, 0, 0), unreal.Vector(0.25, 0.29, 0.27))
# A shirt's bow over the jeans: heights and widths in the reference pose, feet at 0, the arms out past HEM_ARM_CM.
HEM_TOP_CM, HEM_RAMP_CM, HEM_PUSH_CM = 125.0, 25.0, 2.0
HEM_ARM_CM, HEM_ARM_RAMP_CM = 30.0, 8.0
JEANS_COLOR_PARAM = "Diffuse"
# The rifle's muzzle is along its +Y and its pivot at the grip; yaw -90 turns that onto the frame's X (hand to hand).
RIFLE_OFFSET = unreal.Transform(unreal.Vector(0.0, 0.0, -2.0), unreal.Rotator(0, 0, -90), unreal.Vector(1, 1, 1))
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


# The block's surfaces (D58). cm per tile at the size the scans were made, so a block is a block and a crack is a crack,
# and tints that leave asphalt dark. The G0 street keeps SURF's own figures and M_WorldPBR.
SIZE2 = {"rough": 220, "paint": 220, "old": 220, "asphalt": 200, "pave": 200, "dirt": 220, "rust": 150}
TINT2 = {"asphalt": 1.1}


def world_material2():
    """Megascans on anything, laid on from three sides and blended by which way the surface faces (D58). The first
    material chose one side per face: that turned the scans upside down on walls, mirrored them on opposite faces,
    stretched them on anything tilted, and lit their bumps by the cube's own axes. Here each projection is the right
    way up and reads left to right from outside, a tilted face mixes the two it lies between, and the normal map is
    turned into the world with each projection's own axes."""
    path = DIR + "/M_WorldTri"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset("M_WorldTri", DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("tangent_space_normal", False)
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -2200, 0)
    nor = expr(m, unreal.MaterialExpressionVertexNormalWS, -2200, 150)
    size = expr(m, unreal.MaterialExpressionScalarParameter, -2200, 300, parameter_name="Size", default_value=200.0)
    tint = expr(m, unreal.MaterialExpressionScalarParameter, -700, 700, parameter_name="Tint", default_value=1.0)
    g1s = expr(m, unreal.MaterialExpressionConstant, -2200, 450, r=1370.0)
    g2s = expr(m, unreal.MaterialExpressionConstant, -2200, 550, r=3910.0)
    f2, f3, f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT2, unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1
    pns = [("P", pos), ("N", nor), ("S", size)]
    # V runs down an image, so up the wall is -V; U runs to the right of someone facing the wall.
    uvx = custom(m, -1900, -200, "return float2(-P.y * (N.x < 0 ? -1.0 : 1.0), -P.z) / S;", f2, pns)
    uvy = custom(m, -1900, 0, "return float2(P.x * (N.y < 0 ? -1.0 : 1.0), -P.z) / S;", f2, pns)
    uvz = custom(m, -1900, 200, "return P.xy / S;", f2, pns)
    big = "float2 t = abs(N.z) > 0.7 ? P.xy : float2(P.x + P.y, -P.z); return t / S;"
    uv1 = custom(m, -1900, 450, big, f2, [("P", pos), ("N", nor), ("S", g1s)])
    uv2 = custom(m, -1900, 600, big, f2, [("P", pos), ("N", nor), ("S", g2s)])
    wgt = custom(m, -1900, 800, "float3 w = pow(abs(N), 6.0); return w / (w.x + w.y + w.z);", f3, [("N", nor)])
    b, n, o = tex("rough")
    orm = (unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
           if o.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_MASKS
           else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    grime = tex("old")[0]
    p2d = unreal.MaterialExpressionTextureSampleParameter2D
    col = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR

    def three(param, texture, sampler, y):
        out = []
        for k, u in enumerate((uvx, uvy, uvz)):
            s = expr(m, p2d, -1500, y + k * 220, parameter_name=param, texture=texture, sampler_type=sampler)
            MEL.connect_material_expressions(u, "", s, "UVs")
            out.append(s)
        return out

    sb = three("BC", b, col, -900)
    sn = three("N", n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -200)
    so = three("ORM", o, orm, 500)
    g1 = expr(m, p2d, -1500, 1200, parameter_name="G1", texture=grime, sampler_type=col)
    g2 = expr(m, p2d, -1500, 1420, parameter_name="G2", texture=grime, sampler_type=col)
    MEL.connect_material_expressions(uv1, "", g1, "UVs")
    MEL.connect_material_expressions(uv2, "", g2, "UVs")
    blend = "return A.rgb * W.x + B.rgb * W.y + C.rgb * W.z;"
    base = custom(m, -1000, -700, blend, f3, [("A", sb[0]), ("B", sb[1]), ("C", sb[2]), ("W", wgt)])
    mask = custom(m, -1000, 500, blend, f3, [("A", so[0]), ("B", so[1]), ("C", so[2]), ("W", wgt)])
    # A tangent normal's x runs along U, its y along V, its z out of the surface: here those are world axes.
    turn = ("float sx = N.x < 0 ? -1.0 : 1.0; float sy = N.y < 0 ? -1.0 : 1.0; float sz = N.z < 0 ? -1.0 : 1.0;"
            "float3 nx = float3(A.z * sx, -A.x * sx, -A.y);"
            "float3 ny = float3(B.x * sy, B.z * sy, -B.y);"
            "float3 nz = float3(C.x, C.y, C.z * sz);"
            "return normalize(nx * W.x + ny * W.y + nz * W.z);")
    wn = custom(m, -1000, -100, turn, f3, [("A", sn[0]), ("B", sn[1]), ("C", sn[2]), ("W", wgt), ("N", nor)])
    mix = ("float a = dot(G1.rgb, float3(.33,.33,.33)); float b = dot(G2.rgb, float3(.33,.33,.33));"
           "float h = saturate(P.z / 240.0);"
           "float k = lerp(0.6, 1.3, saturate((a - 0.12) * 2.4)) * lerp(0.72, 1.18, saturate((b - 0.12) * 2.4)) * lerp(0.74, 1.0, h);"
           "return A * k * T;")
    mx = custom(m, -600, -500, mix, f3, [("A", base), ("G1", g1), ("G2", g2), ("P", pos), ("T", tint)])
    MEL.connect_material_property(mx, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wn, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(custom(m, -600, 450, "return V.g;", f1, [("V", mask)]), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(custom(m, -600, 600, "return V.r;", f1, [("V", mask)]), "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


# Displaced surfaces (D69), ported from Fat Cap's recipe (its tools\surface_pass.py, M_FC_SurfTri). Needs Nanite, which
# D69 turned on. Only the block uses it: build_block01 sets DISP, and box() then gives an axis-aligned engine cube with
# one of these surfaces the Nanite cube and an MI3_*. Tilted and thin boxes, and everything else, stay as they were.
# name: (Megascans height map, or a 2K Fab JPG under HEIGHT_SRC; magnitude cm; centre; hex rotation, None = no hex).
# Magnitude and centre come from each map's 2nd/98th percentile (the scans use only part of 0..1). Walls displace inward
# only (centre at the map's top), so faces stay where they were built and stains still land on them.
DISP_SURF = {
    "rough": ("Rough_Concrete_Wall_ugtmdgvew/High/ugtmdgvew_tier_1/Textures/T_ugtmdgvew_4K_H", 3.0, 0.72, 0.0),   # 0.48..0.72; board grain stays upright
    "paint": ("Painted_Concrete_Wall_ugkkedvlw_2K_Displacement.jpg", 2.0, 1.0, 1.0),                            # 0.73..0.99
    "block": ("Concrete_Block_Wall_ugsifevlw/High/ugsifevlw_tier_1/Textures/T_ugsifevlw_4K_H", 9.6, 0.97, None),  # 0.71..0.96: mortar about 2.5 cm
    "cinder": ("Cinder_Blocks_Wall_tbzqcdsr_2K_Displacement.jpg", 9.0, 0.76, None),                              # 0.49..0.76: mortar about 2.4 cm
    "old": ("Old_Concrete_rm4kshp0/High/rm4kshp0_tier_1/Textures/T_rm4kshp0_4K_H", 2.0, 0.75, 1.0),             # 0.26..0.75
    "asphalt": ("Cracked_Asphalt_vi4hcfo/High/vi4hcfo_tier_1/Textures/T_vi4hcfo_4K_H", 3.0, 0.63, 1.0),         # 0.35..0.63: cracks about 1 cm
    "gravel": ("Gravel_Ground_vi0maebg/High/vi0maebg_tier_1/Textures/T_vi0maebg_4K_H", 4.0, 0.62, 1.0),         # 0.30..0.73
    "dirt": ("Dirt_Ground_xdhhdgq/High/xdhhdgq_tier_1/Textures/T_xdhhdgq_4K_H", 5.0, 0.70, 1.0),                # 0.40..0.71
}
HEIGHT_DIR = DIR + "/Height"
HEIGHT_SRC = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Content", "World", "Dressed", "Height", "src"))
NCUBE_PATH = DIR + "/SM_Cube_Nanite"
DISP = None             # {MI2 path: MI3}; None leaves box() exactly as it was (the G0 street)
DISP_MIN_CM = 8.0       # thinner boxes keep M_WorldTri: inward relief from both faces would meet in the middle
DISP_EPS = 1.0 / 1024.0  # two texels of a 2K height map (the 4K ones are capped to 2K)

# The surface is chosen per face from the vertex normal, with M_WorldTri's projections (right way up, reading left to
# right from outside), so a displaced box and an undisplaced neighbour on the same face line up.
DUV = """float3 a = abs(N);
if (a.z >= max(a.x, a.y)) return P.xy / S;
if (a.x >= a.y) return float2(-P.y * (N.x < 0 ? -1.0 : 1.0), -P.z) / S;
return float2(P.x * (N.y < 0 ? -1.0 : 1.0), -P.z) / S;"""
# Shading normal in world space from the same height the geometry moves by (three taps), so light and relief agree; the
# scanned normal map's xy adds detail on top. U and V are the world directions of this face's u and v.
DNRM = """float3 n = normalize(VN);
float3 a = abs(n);
float3 U = float3(1, 0, 0);
float3 V = float3(0, 1, 0);
if (a.z < max(a.x, a.y)) {
    U = (a.x >= a.y) ? float3(0, n.x < 0 ? 1.0 : -1.0, 0) : float3(n.y < 0 ? -1.0 : 1.0, 0, 0);
    V = float3(0, 0, -1);
}
float k = Strength * DispCm / (Eps * TileCm);
float3 hn = normalize(n - GS.x * k * U - GS.y * k * V);
return normalize(hn + Detail * (DS.x * U + DS.y * V));"""
# Nanite displaces in the mesh's local space, so depth is multiplied by the box's scale along the face normal: divide it
# back out (the cube is BaseCm across). Within EdgeCm of a face's edge the relief fades to the surface, so the faces of a
# hard-edged cube don't pull apart at its corners. DispCentre must equal the instance's displacement centre.
DDSP = """float3 n = normalize(VN);
float3 a = abs(n);
float3 r = abs(WP - OP);
float3 hb = Bounds * 0.5;
float s;
float2 e;
if (a.z >= max(a.x, a.y)) { s = Bounds.z; e = hb.xy - r.xy; }
else if (a.x >= a.y) { s = Bounds.x; e = hb.yz - r.yz; }
else { s = Bounds.y; e = hb.xz - r.xz; }
s = max(s / BaseCm, 0.001);
float h = lerp(DispCentre, H, saturate(min(e.x, e.y) / EdgeCm));
return DispCentre + (h - DispCentre) / s;"""
# Hex stochastic tiling (Mikkelsen / Heitz-Neyret): three cells a pixel, each offset and optionally turned.
DHEXUV = """float2 st = UV * HexScale * 3.46410162;
float2x2 g2s = float2x2(1.0, 0.0, -0.57735027, 1.15470054);
float2 sk = mul(g2s, st);
float2 b = floor(sk);
float3 t = float3(frac(sk), 0);
t.z = 1.0 - t.x - t.y;
float s = step(0.0, -t.z);
float s2 = 2.0 * s - 1.0;
W = float3(-t.z * s2, s - t.y * s2, s - t.x * s2);
float2 v[3] = { b + float2(s, s), b + float2(s, 1.0 - s), b + float2(1.0 - s, s) };
float2 uvs[3];
float2 rs[3];
for (int i = 0; i < 3; i++) {
    float3 h = frac(sin(float3(dot(v[i], float2(127.1, 311.7)), dot(v[i], float2(269.5, 183.3)), dot(v[i], float2(419.2, 371.9)))) * 43758.5453);
    float a = (h.z - 0.5) * 6.2831853 * RotAmt;
    float2 cs = float2(cos(a), sin(a));
    rs[i] = cs;
    uvs[i] = float2(cs.x * UV.x - cs.y * UV.y, cs.y * UV.x + cs.x * UV.y) + h.xy * 8.0;
}
UV2 = uvs[1]; UV3 = uvs[2]; R1 = rs[0]; R2 = rs[1]; R3 = rs[2];
return uvs[0];"""
# The three cells blended, sharpened and leaning to the higher height (cracks and stones win, not a mushy average);
# gradients and normal xy come back from each cell's turned frame into the face's.
DHEXBLEND = """float3 h = float3(H1, H2, H3);
float3 w = W * lerp(1.0.xxx, h + 0.05, HeightBias);
w = pow(max(w, 1e-5), Sharp);
w /= (w.x + w.y + w.z);
float2 g1 = float2(HU1 - H1, HV1 - H1);
float2 g2 = float2(HU2 - H2, HV2 - H2);
float2 g3 = float2(HU3 - H3, HV3 - H3);
g1 = float2(R1.x * g1.x + R1.y * g1.y, -R1.y * g1.x + R1.x * g1.y);
g2 = float2(R2.x * g2.x + R2.y * g2.y, -R2.y * g2.x + R2.x * g2.y);
g3 = float2(R3.x * g3.x + R3.y * g3.y, -R3.y * g3.x + R3.x * g3.y);
G = g1 * w.x + g2 * w.y + g3 * w.z;
Col = C1 * w.x + C2 * w.y + C3 * w.z;
Msk = M1 * w.x + M2 * w.y + M3 * w.z;
float2 n1 = float2(R1.x * N1.x + R1.y * N1.y, -R1.y * N1.x + R1.x * N1.y);
float2 n2 = float2(R2.x * N2.x + R2.y * N2.y, -R2.y * N2.x + R2.x * N2.y);
float2 n3 = float2(R3.x * N3.x + R3.y * N3.y, -R3.y * N3.x + R3.x * N3.y);
NT = n1 * w.x + n2 * w.y + n3 * w.z;
return dot(h, w);"""


PEEL_TEX = "/Game/ModularCourtyard/Textures/Wall/Old_brick/"     # its height map sinks the bricks
PEEL_BRICK = "/Game/StarterContent/Textures/"                        # its colour and normal show them
PEEL = {"paint": 1.0, "rough": 0.85}      # M_WorldDisp's Peel per surface: rendered walls lose their render (D74)
# x: brick showing (1) or render (0), with a crumbled edge; y: the dirty rim just outside it. Vertical faces only.
DPEEL = """struct Fn {
 float h(float3 p) { float3 q = frac(p * 0.1031); q += dot(q, q.zyx + 31.32); return frac((q.x + q.y) * q.z); }    // no sin: a GPU sin of a large number is not random
 float v(float3 p) { float3 i = floor(p); float3 f = frac(p); f = f * f * (3.0 - 2.0 * f);
  return lerp(lerp(lerp(h(i), h(i + float3(1, 0, 0)), f.x), lerp(h(i + float3(0, 1, 0)), h(i + float3(1, 1, 0)), f.x), f.y),
              lerp(lerp(h(i + float3(0, 0, 1)), h(i + float3(1, 0, 1)), f.x), lerp(h(i + float3(0, 1, 1)), h(i + float3(1, 1, 1)), f.x), f.y), f.z); }
 float fbm(float3 p) { return 0.5 * v(p) + 0.25 * v(p * 2.03) + 0.125 * v(p * 4.01) + 0.0625 * v(p * 8.07); }
}; Fn fn;
float big = fn.fbm(P / 120.0 + 7.0);
float fine = fn.fbm(P / 5.0 + 17.0);
float grit = fn.v(P / 1.4 + 3.0);
float foot = saturate(1.0 - P.z / 280.0);
float thr = lerp(0.555, 0.48, foot) + (1.0 - Peel) * 0.08;
float v = big + 0.11 * (fine - 0.5) + 0.035 * (grit - 0.5);
float on = (Peel > 0.0 && abs(N.z) < 0.5) ? 1.0 : 0.0;
float k = saturate((v - thr) * 160.0);
return on * float2(k, saturate((v - thr + 0.03) * 45.0) * (1.0 - k));"""


def _link(a, ao, b, bi):
    if not MEL.connect_material_expressions(a, ao, b, bi):
        raise RuntimeError(f"could not link {a.get_name()}.{ao} -> {b.get_name()}.{bi}")


def _custom(m, x, y, code, out, inputs, desc, outputs=()):
    """custom(), but inputs are named first and wired by the caller (some come from extra outputs)."""
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("output_type", out)
    c.set_editor_property("description", desc)
    rows = []
    for name in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        rows.append(i)
    c.set_editor_property("inputs", rows)
    if outputs:
        outs = []
        for name, t in outputs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", t)
            outs.append(o)
        c.set_editor_property("additional_outputs", outs)
    return c


def _scaling(mag, centre):
    s = unreal.DisplacementScaling()
    s.set_editor_property("magnitude", mag)
    s.set_editor_property("center", centre)
    return s


def height_tex(name):
    """The surface's height map as linear grayscale, at most 2K. Megascans ship them as TC_ALPHA; the Nanite
    displacement input needs SAMPLERTYPE_LINEAR_GRAYSCALE on TC_GRAYSCALE (anything else: "Error on property
    Displacement" and the checker). Two scans have no height map on disk and come from Fab's 2K JPGs."""
    src = DISP_SURF[name][0]
    if src.endswith(".jpg"):
        path = f"{HEIGHT_DIR}/T_{name}_H"
        t = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if t is None:
            task = unreal.AssetImportTask()
            for k, v in (("filename", os.path.join(HEIGHT_SRC, src)), ("destination_path", HEIGHT_DIR),
                         ("destination_name", f"T_{name}_H"), ("automated", True), ("save", False), ("replace_existing", True)):
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            t = EAL.load_asset(path)
    else:
        t = unreal.load_asset(MS + "Surfaces/" + src)
    if t is None:
        raise RuntimeError(f"no height map for {name}: {src}")
    if (t.get_editor_property("compression_settings") != unreal.TextureCompressionSettings.TC_GRAYSCALE
            or t.get_editor_property("srgb") or t.get_editor_property("max_texture_size") != 2048):
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
        t.set_editor_property("max_texture_size", 2048)
        EAL.save_loaded_asset(t, False)
    return t


_NCUBE = []


# Nanite meshes on the block whose Megascans materials lack the Nanite usage: in a game nothing can set it, so they drew
# the default material once Nanite was on (D69).
NANITE_MATS = ("/Game/Fab/Megascans/3D/Military_Trenches_Sheet_Metal_Corrugated_01_yd0lchcga/Raw/SM_yd0lchcga_tier_0/Materials/MI_yd0lchcga",
               "/Game/Fab/Megascans/3D/Electrical_Boxes_vgyiedcaw/Raw/vgyiedcaw_tier_0/Materials/MI_vgyiedcaw")


def nanite_usage(m):
    base = m.get_base_material()
    if not MEL.has_material_usage(base, unreal.MaterialUsage.MATUSAGE_NANITE):
        MEL.set_base_material_usage(base, unreal.MaterialUsage.MATUSAGE_NANITE, True)
        MEL.recompile_material(base)
        EAL.save_loaded_asset(base)


def nanite_cube():
    if _NCUBE:
        return _NCUBE[0]
    if not EAL.does_asset_exist(NCUBE_PATH):
        EAL.duplicate_asset("/Engine/BasicShapes/Cube", NCUBE_PATH)
    m = EAL.load_asset(NCUBE_PATH)
    ns = m.get_editor_property("nanite_settings")
    if not ns.get_editor_property("enabled"):
        ns.set_editor_property("enabled", True)
        m.set_editor_property("nanite_settings", ns)
        EAL.save_loaded_asset(m, False)
    _NCUBE.append(m)
    return m


def world_material_disp():
    """M_WorldDisp: M_WorldTri's surfaces with real relief (D69). Rebuilt in place on every run, so the MI3_* and the level
    keep pointing at it. Every texture read is an engine sampler on the shared wrap sampler; Custom nodes only do the
    maths (Nanite's derivatives work for engine samplers, not for reads inside Custom HLSL)."""
    path = DIR + "/M_WorldDisp"
    m = EAL.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset("M_WorldDisp", DIR, unreal.Material, unreal.MaterialFactoryNew())
    if not m:
        raise RuntimeError("could not make " + path)
    MEL.delete_all_material_expressions(m)
    st = unreal.MaterialSamplerType
    F1, F2, F3 = (unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                  unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -3200, 0)
    vn = expr(m, unreal.MaterialExpressionVertexNormalWS, -3200, 200)
    op = expr(m, unreal.MaterialExpressionObjectPositionWS, -3200, 400)
    bounds = expr(m, unreal.MaterialExpressionObjectBounds, -3200, 600)

    def sp(name, v, x, y):
        return expr(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=v)
    size = sp("Size", 220.0, -3200, 800)
    tint = sp("Tint", 1.0, -600, -700)
    disp = sp("DispCm", 3.0, -600, 1500)
    dcen = sp("DispCentre", 1.0, -600, 1560)
    stren = sp("NormalStrength", 1.0, -600, 1620)
    basecm = sp("BaseCm", 100.0, -600, 1680)
    edgecm = sp("EdgeCm", 4.0, -600, 1740)
    detail = sp("DetailNormal", 0.7, -600, 1800)
    hexscale = sp("HexScale", 1.0, -2400, 2600)
    rotamt = sp("HexRotation", 1.0, -2400, 2660)
    sharp = sp("HexSharpness", 4.0, -1000, 2700)
    hbias = sp("HexHeightBias", 0.6, -1000, 2760)
    eps = expr(m, unreal.MaterialExpressionConstant, -600, 1860, r=DISP_EPS)

    uv = _custom(m, -2800, 0, DUV, F2, ["P", "N", "S"], "FaceUV")
    for src, pin in ((wp, "P"), (vn, "N"), (size, "S")):
        _link(src, "", uv, pin)
    b, n, o = tex("rough")
    h_default = height_tex("rough")

    def sample(name, texture, stype, x, y, uvs, uvs_out=""):
        s = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, x, y, parameter_name=name, texture=texture, sampler_type=stype)
        s.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        _link(uvs, uvs_out, s, "UVs")
        return s

    def offset(uvs, du, dv, x, y):
        a = expr(m, unreal.MaterialExpressionAdd, x, y)
        c = expr(m, unreal.MaterialExpressionConstant2Vector, x - 150, y, r=du, g=dv)
        _link(uvs, "", a, "A")
        _link(c, "", a, "B")
        return a

    def taps(uvs, x, y):
        g = st.SAMPLERTYPE_LINEAR_GRAYSCALE
        return (sample("H", h_default, g, x, y, uvs), sample("H", h_default, g, x, y + 200, offset(uvs, DISP_EPS, 0.0, x - 150, y + 200)),
                sample("H", h_default, g, x, y + 400, offset(uvs, 0.0, DISP_EPS, x - 150, y + 400)))

    # one sample per map (block, cinder)
    bc = sample("BC", b, st.SAMPLERTYPE_COLOR, -900, -500, uv)
    om = sample("ORM", o, st.SAMPLERTYPE_MASKS, -900, -200, uv)
    nm = sample("N", n, st.SAMPLERTYPE_NORMAL, -900, 100, uv)
    hs = taps(uv, -800, 600)

    # hex: three cells, each with explicit gradients (the face uv's DDX/DDY turned into the cell) so the mip doesn't jump
    # at cell edges and draw lines; the height taps keep automatic mips, as they also feed displacement (no DDX there).
    hx = _custom(m, -1800, 3400, DHEXUV, F2, ["UV", "HexScale", "RotAmt"], "HexUV",
                 (("W", F3), ("UV2", F2), ("UV3", F2), ("R1", F2), ("R2", F2), ("R3", F2)))
    _link(uv, "", hx, "UV")
    _link(hexscale, "", hx, "HexScale")
    _link(rotamt, "", hx, "RotAmt")
    ddx = expr(m, unreal.MaterialExpressionDDX, -2400, 3200)
    ddy = expr(m, unreal.MaterialExpressionDDY, -2400, 3260)
    _link(uv, "", ddx, "Value")
    _link(uv, "", ddy, "Value")

    def dsample(name, texture, stype, x, y, uvs, rpin):
        s = sample(name, texture, stype, x, y, uvs)
        outs = []
        for d, yy in ((ddx, y), (ddy, y + 60)):
            r = _custom(m, x - 300, yy, "return float2(R.x * D.x - R.y * D.y, R.y * D.x + R.x * D.y);", F2, ["D", "R"], "RotD")
            _link(d, "", r, "D")
            _link(hx, rpin, r, "R")
            outs.append(r)
        s.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_DERIVATIVE)
        _link(outs[0], "", s, "DDX(UVs)")
        _link(outs[1], "", s, "DDY(UVs)")
        return s

    cells = []
    for i, pin in enumerate(("", "UV2", "UV3")):
        y = 3400 + i * 1400
        ci = expr(m, unreal.MaterialExpressionAdd, -1500, y, const_b=0.0)     # pass-through, so an extra output acts as a plain node
        _link(hx, pin, ci, "A")
        rp = f"R{i + 1}"
        cells.append((dsample("BC", b, st.SAMPLERTYPE_COLOR, -1200, y, ci, rp),
                      dsample("ORM", o, st.SAMPLERTYPE_MASKS, -1200, y + 200, ci, rp),
                      taps(ci, -1200, y + 400),
                      dsample("N", n, st.SAMPLERTYPE_NORMAL, -1200, y + 1000, ci, rp)))
    hb = _custom(m, -700, 3600, DHEXBLEND, F1,
                 ["W", "H1", "H2", "H3", "HU1", "HU2", "HU3", "HV1", "HV2", "HV3", "R1", "R2", "R3",
                  "C1", "C2", "C3", "M1", "M2", "M3", "N1", "N2", "N3", "HeightBias", "Sharp"], "HexBlend",
                 (("G", F2), ("Col", F3), ("Msk", F3), ("NT", F2)))
    _link(hx, "W", hb, "W")
    for i, (cb, cm, (h0, hu, hv), cn) in enumerate(cells):
        k = str(i + 1)
        _link(h0, "R", hb, "H" + k)
        _link(hu, "R", hb, "HU" + k)
        _link(hv, "R", hb, "HV" + k)
        _link(hx, "R" + k, hb, "R" + k)
        _link(cb, "RGB", hb, "C" + k)
        _link(cm, "RGB", hb, "M" + k)
        _link(cn, "RGB", hb, "N" + k)
    _link(hbias, "", hb, "HeightBias")
    _link(sharp, "", hb, "Sharp")

    def switch(on, on_out, off, off_out, x, y):
        s = expr(m, unreal.MaterialExpressionStaticSwitchParameter, x, y, parameter_name="HexTiling", default_value=False)
        _link(on, on_out, s, "True")
        _link(off, off_out, s, "False")
        return s
    gsu = expr(m, unreal.MaterialExpressionSubtract, -650, 950)
    gsv = expr(m, unreal.MaterialExpressionSubtract, -650, 1050)
    _link(hs[1], "R", gsu, "A")
    _link(hs[0], "R", gsu, "B")
    _link(hs[2], "R", gsv, "A")
    _link(hs[0], "R", gsv, "B")
    g1 = expr(m, unreal.MaterialExpressionAppendVector, -500, 1000)
    _link(gsu, "", g1, "A")
    _link(gsv, "", g1, "B")
    nxy = expr(m, unreal.MaterialExpressionComponentMask, -500, 100, r=True, g=True, b=False, a=False)
    _link(nm, "RGB", nxy, "")
    hside = switch(hb, "", hs[0], "R", -350, 900)
    gside = switch(hb, "G", g1, "", -350, 1000)
    cside = switch(hb, "Col", bc, "RGB", -350, -500)
    mside = switch(hb, "Msk", om, "RGB", -350, -200)
    nside = switch(hb, "NT", nxy, "", -350, 100)

    # Render come off the wall (D74): where Peel > 0, patches of brick show through, sunk the render's depth, most at the
    # wall's foot, with a dirty rim. Peel is 0 on every surface but rendered walls, and 0 does nothing.
    peel = sp("Peel", 0.0, -2400, -1600)
    brickcm = sp("BrickCm", 110.0, -2400, -1540)
    buv = _custom(m, -2100, -1600, "return UV * S / B;", F2, ["UV", "S", "B"], "BrickUV")
    for src, pin in ((uv, "UV"), (size, "S"), (brickcm, "B")):
        _link(src, "", buv, pin)
    pbc = sample("PBC", unreal.load_asset(PEEL_BRICK + "T_Brick_Clay_Old_D"), st.SAMPLERTYPE_COLOR, -1800, -1800, buv)
    pnm = sample("PN", unreal.load_asset(PEEL_BRICK + "T_Brick_Clay_Old_N"), st.SAMPLERTYPE_NORMAL, -1800, -1600, buv)
    ph_tex = unreal.load_asset(PEEL_TEX + "T_Old_Brick_height")
    if ph_tex.get_editor_property("compression_settings") != unreal.TextureCompressionSettings.TC_GRAYSCALE or ph_tex.get_editor_property("srgb"):
        ph_tex.set_editor_property("srgb", False)
        ph_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
        EAL.save_loaded_asset(ph_tex)
    phm = sample("PH", ph_tex, st.SAMPLERTYPE_LINEAR_GRAYSCALE, -1800, -1400, buv)
    pk = _custom(m, -1500, -1500, DPEEL, F2, ["P", "N", "Peel"], "PeelMask")
    for src, pin in ((wp, "P"), (vn, "N"), (peel, "Peel")):
        _link(src, "", pk, pin)
    hpeel = _custom(m, -250, 1650, "return lerp(H, 0.12 + 0.12 * B, K.x);", F1, ["H", "B", "K"], "PeelHeight")
    for src, out, pin in ((hside, "", "H"), (phm, "R", "B"), (pk, "", "K")):
        _link(src, out, hpeel, pin)
    npeel = _custom(m, -250, 150, "return lerp(D, B.xy, K.x);", F2, ["D", "B", "K"], "PeelNormal")
    for src, out, pin in ((nside, "", "D"), (pnm, "RGB", "B"), (pk, "", "K")):
        _link(src, out, npeel, pin)
    nside, hside = npeel, hpeel

    nrm = _custom(m, -100, 1100, DNRM, F3, ["VN", "GS", "DispCm", "TileCm", "Eps", "Strength", "DS", "Detail"], "HeightNormal")
    for src, out, pin in ((vn, "", "VN"), (gside, "", "GS"), (disp, "", "DispCm"), (size, "", "TileCm"), (eps, "", "Eps"),
                          (stren, "", "Strength"), (nside, "", "DS"), (detail, "", "Detail")):
        _link(src, out, nrm, pin)
    dsp = _custom(m, -100, 1700, DDSP, F1, ["H", "VN", "WP", "OP", "Bounds", "BaseCm", "DispCentre", "EdgeCm"], "DisplacementTrueDepth")
    for src, out, pin in ((hside, "", "H"), (vn, "", "VN"), (wp, "", "WP"), (op, "", "OP"), (bounds, "", "Bounds"),
                          (basecm, "", "BaseCm"), (dcen, "", "DispCentre"), (edgecm, "", "EdgeCm")):
        _link(src, out, dsp, pin)

    # M_WorldTri's grime, unchanged, so a displaced box matches the undisplaced ones beside it
    g1s = expr(m, unreal.MaterialExpressionConstant, -2200, -1200, r=1370.0)
    g2s = expr(m, unreal.MaterialExpressionConstant, -2200, -1100, r=3910.0)
    big = "float2 t = abs(N.z) > 0.7 ? P.xy : float2(P.x + P.y, -P.z); return t / S;"
    grime = tex("old")[0]
    gs = []
    for k, (s_, y) in enumerate(((g1s, -1200), (g2s, -1000))):
        u = _custom(m, -1900, y, big, F2, ["P", "N", "S"], "GrimeUV")
        for src, pin in ((wp, "P"), (vn, "N"), (s_, "S")):
            _link(src, "", u, pin)
        gs.append(sample(f"G{k + 1}", grime, st.SAMPLERTYPE_COLOR, -1500, y, u))
    mix = ("float a = dot(G1.rgb, float3(.33,.33,.33)); float b = dot(G2.rgb, float3(.33,.33,.33));"
           "float h = saturate(P.z / 240.0);"
           "float k = lerp(0.6, 1.3, saturate((a - 0.12) * 2.4)) * lerp(0.72, 1.18, saturate((b - 0.12) * 2.4)) * lerp(0.74, 1.0, h);"
           "return A * k * T;")
    col = _custom(m, -100, -600, mix, F3, ["A", "G1", "G2", "P", "T"], "Grime")
    for src, out, pin in ((cside, "", "A"), (gs[0], "RGB", "G1"), (gs[1], "RGB", "G2"), (wp, "", "P"), (tint, "", "T")):
        _link(src, out, col, pin)
    # the brick takes the same grime as the render round it, a little darker, and the rim of the patch is dirtier still
    colp = _custom(m, 100, -600, "float3 c = lerp(A, B * 0.7, K.x); return c * (1.0 - 0.32 * K.y);", F3, ["A", "B", "K", "T"], "PeelColour")
    for src, out, pin in ((col, "", "A"), (pbc, "RGB", "B"), (pk, "", "K"), (tint, "", "T")):
        _link(src, out, colp, pin)
    col = colp
    rough = _custom(m, -100, -300, "return lerp(V.g, 0.9, K.x);", F1, ["V", "K"], "Roughness")
    _link(mside, "", rough, "V")
    _link(pk, "", rough, "K")
    occ = _custom(m, -100, -200, "return V.r;", F1, ["V"], "AO")
    _link(mside, "", occ, "V")

    mma = expr(m, unreal.MaterialExpressionMakeMaterialAttributes, 400, 0)
    for src, pin in ((col, "BaseColor"), (rough, "Roughness"), (occ, "AmbientOcclusion"), (nrm, "Normal"), (dsp, "Displacement")):
        _link(src, "", mma, pin)
    m.set_editor_property("use_material_attributes", True)
    MEL.connect_material_property(mma, "", unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    m.set_editor_property("tangent_space_normal", False)
    m.set_editor_property("enable_tessellation", True)
    m.set_editor_property("enable_displacement_fade", True)
    m.set_editor_property("displacement_scaling", _scaling(3.0, 1.0))
    MEL.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE, True)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def displaced(mats):
    """The block's MI3_* on M_WorldDisp, one per DISP_SURF entry, keyed by the MI2_* they stand in for (for DISP)."""
    parent = world_material_disp()
    nanite_cube()
    for path in NANITE_MATS:
        nanite_usage(unreal.load_asset(path))
    out = {}
    for name, (_, mag, centre, hexrot) in DISP_SURF.items():
        size, tint = SURF[name][3], SURF[name][4]
        size, tint = SIZE2.get(name, size), TINT2.get(name, tint)
        path = f"{DIR}/MI3_{name}"
        mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(f"MI3_{name}", DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        if not mi:
            raise RuntimeError(f"could not make or load {path}")
        MEL.set_material_instance_parent(mi, parent)
        b, n, o = tex(name)
        for k, v in (("BC", b), ("N", n), ("ORM", o), ("H", height_tex(name))):
            MEL.set_material_instance_texture_parameter_value(mi, k, v)
        for k, v in (("Size", size), ("Tint", tint), ("DispCm", mag), ("DispCentre", centre), ("HexRotation", hexrot or 0.0)):
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.set_material_instance_static_switch_parameter_value(mi, "HexTiling", hexrot is not None)
        MEL.set_material_instance_scalar_parameter_value(mi, "Peel", float(PEEL.get(name, 0.0)))
        if name in PEEL:
            unreal.log(f"STRINGER MI3_{name} Peel={MEL.get_material_instance_scalar_parameter_value(mi, 'Peel')}")
        ov = mi.get_editor_property("base_property_overrides")
        ov.set_editor_property("override_displacement_scaling", True)
        ov.set_editor_property("displacement_scaling", _scaling(mag, centre))
        mi.set_editor_property("base_property_overrides", ov)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        out[mats[name].get_path_name()] = mi
    return out


NOISE3 = ("struct Fn {"
          " float h(float3 p) { return frac(sin(dot(p, float3(127.1, 311.7, 74.7))) * 43758.5453); }"
          " float v(float3 p) { float3 i = floor(p); float3 f = frac(p); f = f * f * (3.0 - 2.0 * f);"
          "  return lerp(lerp(lerp(h(i), h(i + float3(1, 0, 0)), f.x), lerp(h(i + float3(0, 1, 0)), h(i + float3(1, 1, 0)), f.x), f.y),"
          "              lerp(lerp(h(i + float3(0, 0, 1)), h(i + float3(1, 0, 1)), f.x), lerp(h(i + float3(0, 1, 1)), h(i + float3(1, 1, 1)), f.x), f.y), f.z); }"
          " float fbm(float3 p) { return 0.5 * v(p) + 0.25 * v(p * 2.03) + 0.125 * v(p * 4.01) + 0.0625 * v(p * 8.07); }"
          "}; Fn fn;"
          "float a = fn.fbm(P / 45.0); float b = saturate((fn.fbm(P / 6.0 + 31.0) - 0.6) * 6.0);")


def mottled(name, rgb, rough, spec, skinned=False):
    """plain(), for things that have been out in a war (D58): the same colour, uneven, with worn and dirty spots, and a
    surface that isn't one evenness of shine. Worked out from where the thing is, so no texture is needed."""
    path = f"{DIR}/{name}_m"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset(name + "_m", DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", skinned)
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -900, 0)
    base = expr(m, unreal.MaterialExpressionConstant3Vector, -900, 200, constant=unreal.LinearColor(*rgb, 1))
    rg = expr(m, unreal.MaterialExpressionConstant, -900, 350, r=rough)
    c = custom(m, -500, 0, NOISE3 + "return C * (0.7 + 0.55 * a) * lerp(1.0, 0.5, b);", unreal.CustomMaterialOutputType.CMOT_FLOAT3, [("P", pos), ("C", base)])
    r = custom(m, -500, 250, NOISE3 + "return saturate(R * (0.82 + 0.34 * a) + b * 0.3);", unreal.CustomMaterialOutputType.CMOT_FLOAT1, [("P", pos), ("R", rg)])
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(expr(m, unreal.MaterialExpressionConstant, -500, 450, r=spec), "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def road_material(name="M_RoadDirt2"):
    """The block's road surface (D68): asphalt with dirt in it, so it reads from where a person stands. A stain decal
    seen at a glancing angle all but vanishes (D67); a change in the surface's own colour, roughness and bumps does not.
    Mud lies where water runs, which on a crowned road is the gutters and the dips (low P.z), and in patches; pale dust
    lies over the drier crown; the lowest of the mud is wet. Laid on from above: the road faces up."""
    path = f"{DIR}/{name}"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    if not m:
        raise RuntimeError("could not make " + path)
    m.set_editor_property("tangent_space_normal", False)
    f1, f2, f3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -2200, 0)
    nor = expr(m, unreal.MaterialExpressionVertexNormalWS, -2200, 150)
    p2d = unreal.MaterialExpressionTextureSampleParameter2D

    def uv(scale, y):
        return custom(m, -1900, y, f"return P.xy / {scale:.1f};", f2, [("P", pos)])

    def three(name_, scale, y):
        b, n, o = tex(name_)
        orm = (unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
               if o.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_MASKS
               else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        u = uv(scale, y)
        out = []
        for k, (t, st) in enumerate(((b, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), (n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL), (o, orm))):
            s = expr(m, p2d, -1500, y + k * 220, parameter_name=f"{name_}{k}", texture=t, sampler_type=st)
            MEL.connect_material_expressions(u, "", s, "UVs")
            out.append(s)
        return out

    a = three("asphalt", SIZE2["asphalt"], -900)
    d = three("dirt", SIZE2["dirt"], -200)
    grime = tex("old")[0]
    g = []
    for k, scale in enumerate((1370.0, 3910.0)):
        s = expr(m, p2d, -1500, 600 + k * 220, parameter_name=f"G{k + 1}", texture=grime, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        MEL.connect_material_expressions(uv(scale, 600 + k * 220), "", s, "UVs")
        g.append(s)
    fns = NOISE3.split("Fn fn;")[0] + "Fn fn;"
    mask = custom(m, -1000, 900, fns +
                  "float g = saturate((9.0 - P.z) / 4.0);"                        # gutters and dips: the crown is 8 to 16 cm up
                  "float big = fn.fbm(P / 700.0); float fine = fn.fbm(P / 35.0 + 11.0);"
                  "float mud = saturate((g * 0.9 + saturate((big - 0.5) * 3.0) * 0.7 + (fine - 0.5) * 0.7 - 0.3) * 3.0);"
                  "float dust = saturate((fn.fbm(P / 1100.0 + 23.0) - 0.4) * 2.5) * (1.0 - mud) * saturate(0.7 + (fine - 0.5) * 1.5);"
                  "float wet = saturate((g - 0.45) * 2.5) * saturate((fine - 0.3) * 3.0) * mud;"
                  "return float3(mud, dust, wet);", f3, [("P", pos)])
    base = custom(m, -600, -700,
                  "float ga = dot(G1.rgb, float3(.33,.33,.33)); float gb = dot(G2.rgb, float3(.33,.33,.33));"
                  "float k = lerp(0.6, 1.3, saturate((ga - 0.12) * 2.4)) * lerp(0.72, 1.18, saturate((gb - 0.12) * 2.4));"
                  "float3 asph = A.rgb * k * 0.74 * 1.1;"
                  "float3 dirt = D.rgb * 1.25 * lerp(0.85, 1.1, saturate((ga - 0.12) * 2.4));"
                  "float3 c = lerp(asph, dirt * float3(0.8, 0.68, 0.5) * lerp(1.0, 0.45, M.z), M.x);"
                  "float l = dot(dirt, float3(.33,.33,.33)); float3 dust = lerp(float3(l, l, l), dirt, 0.5) * 2.2;"
                  "return lerp(c, dust, M.y * 0.75);", f3, [("A", a[0]), ("D", d[0]), ("G1", g[0]), ("G2", g[1]), ("M", mask)])
    rough = custom(m, -600, 300, "float r = lerp(A.g, D.g, M.x); r = lerp(r, 0.12, M.z); return lerp(r, 0.97, M.y * 0.7);", f1, [("A", a[2]), ("D", d[2]), ("M", mask)])
    occl = custom(m, -600, 450, "return lerp(A.r, D.r, M.x);", f1, [("A", a[2]), ("D", d[2]), ("M", mask)])
    # The scans' bumps tilt the mesh's own normal, so the crown and the crater walls keep their shading.
    bump = custom(m, -600, 0, "float3 t = lerp(A, D, M.x); t.xy *= lerp(1.0, 0.4, M.z); return normalize(N + float3(t.x, t.y, 0));", f3,
                  [("A", a[1]), ("D", d[1]), ("M", mask), ("N", nor)])
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(bump, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(occl, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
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


def glow(name, rgb, strength):
    """Unlit and bright: a thing that is itself a light, like the flame at a muzzle."""
    path = f"{DIR}/{name}"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    c = expr(m, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(rgb[0] * strength, rgb[1] * strength, rgb[2] * strength, 1))
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def loose_hem(m):
    """Bows a shirt's torso out, from the chest down. Garments are fitted to the body one at a time, never to each other, so
    without this the jeans' waist comes up through the hem. Straight out from the body's axis, never along the normals: that
    inflates a collapsed piece of the mesh into a chrome ball beside the figure and opens the cuffs (S16). The sleeves stay put.
    An offset already on the material is this function's own, so it is replaced when the dials change."""
    prop = unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET
    code = (f"return float3(normalize(P.xy), 0) * {HEM_PUSH_CM} * saturate(({HEM_TOP_CM} - P.z) / {HEM_RAMP_CM})"
            f" * saturate(({HEM_ARM_CM} - abs(P.x)) / {HEM_ARM_RAMP_CM});")
    old = MEL.get_material_property_input_node(m, prop)
    if old:
        bow = MEL.get_inputs_for_material_expression(m, old)[0]
        if bow.get_editor_property("code") == code:
            return m
        for node in MEL.get_inputs_for_material_expression(m, bow) + [bow, old]:
            MEL.delete_material_expression(m, node)
    pos = expr(m, unreal.MaterialExpressionPreSkinnedPosition, -900, 1200)
    bow = custom(m, -600, 1200, code, unreal.CustomMaterialOutputType.CMOT_FLOAT3, [("P", pos)])
    world = expr(m, unreal.MaterialExpressionTransform, -300, 1200, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(bow, "", world, "")
    MEL.connect_material_property(world, "", prop)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def flat_texture(name, rgb):
    """A small texture of one sRGB colour."""
    path = f"{DIR}/{name}"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    png = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), name + ".png")
    with open(png, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress((b"\0" + bytes(rgb) * 8) * 8)) + chunk(b"IEND", b""))
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = png, DIR, name
    task.automated, task.save, task.replace_existing = True, True, True
    tools.import_asset_tasks([task])
    return EAL.load_asset(path)


# The cast's cloth colours (D70), sRGB: what StringerPuppetSync sets as a garment's base colour. Plain and washed out.
CLOTH = {"White": (214, 210, 198), "Cream": (200, 188, 158), "PaleBlue": (146, 166, 186), "FadedRed": (138, 72, 62),
         "Brown": (98, 76, 56), "Grey": (118, 118, 112), "Mustard": (166, 138, 64), "Rust": (146, 92, 60), "Sage": (122, 134, 106),
         "Drab": (94, 90, 70), "Black": (38, 38, 38), "Khaki": (148, 134, 100)}


def cloth_colours():
    """T_Cloth_<name> for each of CLOTH, plus the army's T_Olive."""
    flat_texture("T_Olive", (74, 77, 63))
    return {k: flat_texture("T_Cloth_" + k, rgb) for k, rgb in CLOTH.items()}


def garment_in(name, parent, param, tex):
    """A premade garment in another colour. It keeps its fabric normals: a plain material on it reads as a smooth egg."""
    path = f"{DIR}/{name}"
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(parent))
    MEL.set_material_instance_texture_parameter_value(mi, param, tex)     # always returns False, whatever happened
    if MEL.get_material_instance_texture_parameter_value(mi, param) != tex:
        raise RuntimeError(f"{parent} has no texture parameter {param}")
    EAL.save_loaded_asset(mi)
    return mi


def stain_material():
    """A deferred decal that only darkens: a ragged patch on the ground, or runs down a wall. Its breakup is noise worked
    out from the world position, so no two stains match and nothing depends on how bright some texture happens to be."""
    path = DIR + "/M_Grime3"      # 3: four shapes (ground patch, wall run, wall patch, worn paint)
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset("M_Grime3", DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1600, 200)
    wall = expr(m, unreal.MaterialExpressionScalarParameter, -1600, 350, parameter_name="Wall", default_value=0.0)
    flip = expr(m, unreal.MaterialExpressionScalarParameter, -1600, 450, parameter_name="Flip", default_value=0.0)
    strength = expr(m, unreal.MaterialExpressionScalarParameter, -1600, 550, parameter_name="Strength", default_value=0.7)
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -1600, 650, parameter_name="Tint", default_value=unreal.LinearColor(0.02, 0.018, 0.015, 1))
    # A decal's U runs along its local Z (up, on a wall) and V along its local Y (DeferredDecal.usf).
    # Ground: noise laid flat. Wall: the same noise squeezed along the wall and stretched down it, so it reads as runs.
    code = ("struct Fn {"
            " float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }"
            " float v(float2 p) { float2 i = floor(p); float2 f = frac(p); f = f * f * (3.0 - 2.0 * f);"
            "  return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y); }"
            " float fbm(float2 p) { return 0.5 * v(p) + 0.25 * v(p * 2.03) + 0.125 * v(p * 4.01) + 0.0625 * v(p * 8.07); }"
            "}; Fn fn;"
            "float2 q = W > 2.5 ? P.xy / 24.0 : W > 1.5 ? float2(P.x + P.y, P.z) / 38.0 : W > 0.5 ? float2((P.x + P.y) / 45.0, P.z / 500.0) : P.xy / 75.0;"
            "float n = saturate((fn.fbm(q) - 0.3) * 3.0);"
            "float2 c = UV - 0.5;"
            "float r = length(c) * 2.0;"
            "float blob = saturate((1.0 - r) * 3.0) * saturate(0.3 + n * 1.3 - r * 0.45);"
            "float side = saturate((0.5 - abs(c.y)) * 6.0);"
            "float down = F > 0.5 ? 1.0 - UV.x : UV.x;"
            "float run = side * pow(saturate(down), 0.8) * saturate(n * 1.8);"
            "return saturate((W > 2.5 ? saturate(n * 1.5) : (W > 0.5 && W < 1.5) ? run : blob) * S);")
    op = custom(m, -900, 100, code, unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                [("P", pos), ("UV", uv), ("W", wall), ("F", flip), ("S", strength)])
    MEL.connect_material_property(tint, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def puddle_material():
    """Standing water as a decal: dark, flat and smooth, with a ragged edge worked out from the world position."""
    path = DIR + "/M_Puddle"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    m = tools.create_asset("M_Puddle", DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1600, 200)
    code = ("struct Fn {"
            " float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }"
            " float v(float2 p) { float2 i = floor(p); float2 f = frac(p); f = f * f * (3.0 - 2.0 * f);"
            "  return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y); }"
            " float fbm(float2 p) { return 0.5 * v(p) + 0.25 * v(p * 2.03) + 0.125 * v(p * 4.01); }"
            "}; Fn fn;"
            "float r = length(UV - 0.5) * 2.0;"
            "return saturate((0.3 + fn.fbm(P.xy / 55.0) * 1.2 - r * 1.25) * 9.0) * 0.93;")
    op = custom(m, -900, 100, code, unreal.CustomMaterialOutputType.CMOT_FLOAT1, [("P", pos), ("UV", uv)])
    col = expr(m, unreal.MaterialExpressionConstant3Vector, -900, 300, constant=unreal.LinearColor(0.014, 0.013, 0.012, 1))
    rough = expr(m, unreal.MaterialExpressionConstant, -900, 420, r=0.05)
    flat = expr(m, unreal.MaterialExpressionConstant3Vector, -900, 520, constant=unreal.LinearColor(0, 0, 1, 1))
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(flat, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


# Wall strengths are over 1 on purpose: measured in a frame, a wall decal at 0.8 darkened the wall by about a tenth.
STAINS = {      # name: (wall, flip, strength, tint)
    "oil": (0, 0, 0.95, (0.006, 0.006, 0.007)),
    "damp": (0, 0, 0.8, (0.022, 0.02, 0.017)),
    "soot": (0, 0, 0.9, (0.01, 0.009, 0.008)),
    "run": (1, 0, 2.4, (0.02, 0.018, 0.015)),            # dark runs down from a sill or a parapet
    "rust_run": (1, 0, 2.2, (0.11, 0.045, 0.018)),
    "splash": (1, 1, 2.2, (0.045, 0.036, 0.027)),         # dirt thrown up from the ground onto the foot of a wall
    "plume": (1, 1, 3.0, (0.008, 0.007, 0.006)),          # soot up the wall from a burnt-out window
    "scorch": (2, 0, 2.6, (0.01, 0.009, 0.008)),          # a round burn or blast mark on a wall
    "hole": (2, 0, 9.0, (0.004, 0.004, 0.004)),           # the dark of a shell hole
    "pock": (2, 0, 6.0, (0.03, 0.028, 0.025)),            # a bullet strike: chipped render
    "brick": (2, 0, 0.9, (0.085, 0.04, 0.028)),
    "paint": (3, 0, 1.2, (0.62, 0.60, 0.52)),             # road paint: the whole rectangle, worn through by the noise
    "dust": (0, 0, 0.6, (0.20, 0.175, 0.14)),             # pale dust lying on the road (D67)
    "silt": (0, 0, 0.85, (0.14, 0.125, 0.10)),             # what the rain leaves in a gutter
    "mud": (0, 0, 0.95, (0.085, 0.065, 0.045)),
    "brickdust": (0, 0, 0.75, (0.15, 0.065, 0.045)),       # under a wall that was hit
    "base": (0, 0, 0.9, (0.10, 0.095, 0.085)),            # the road's pale base showing where the top course has gone           # brick showing where a shell took the render off
}


_STAINS = {}


def stains():
    if _STAINS:
        return _STAINS
    parent = stain_material()
    out = _STAINS
    for name, (wall, flip, strength, tint) in STAINS.items():
        path = f"{DIR}/MI_Grime_{name}"
        mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if not mi:
            mi = tools.create_asset(f"MI_Grime_{name}", DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        MEL.set_material_instance_scalar_parameter_value(mi, "Wall", float(wall))
        MEL.set_material_instance_scalar_parameter_value(mi, "Flip", float(flip))
        MEL.set_material_instance_scalar_parameter_value(mi, "Strength", float(strength))
        MEL.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1))
        EAL.save_loaded_asset(mi)
        out[name] = mi
    return out


STAIN_DEPTH = 7.0       # half the depth a ground stain reaches through; a level with kerbs sets it deeper


def ground_stain(mat, x, y, w, l, yaw=0.0, z=3.0):
    """A patch w by l cm on the ground. Thin, so it marks the road and the soles of shoes, not legs.
    A decal projects along its X. The component is the actor's root, so the rotation given here is the whole of it."""
    a = eas.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(x, y, z), unreal.Rotator(0, -90, yaw))
    d = a.get_component_by_class(unreal.DecalComponent)
    d.set_decal_material(mat)
    d.set_editor_property("decal_size", unreal.Vector(STAIN_DEPTH, l / 2.0, w / 2.0))
    return a


def wall_stain(mat, x, y, z_mid, nx, ny, w, h):
    """A mark w wide and h tall on a wall whose outward normal is (nx, ny), centred on (x, y, z_mid)."""
    a = eas.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(x, y, z_mid), unreal.Rotator(0, 0, math.degrees(math.atan2(-ny, -nx))))
    d = a.get_component_by_class(unreal.DecalComponent)
    d.set_decal_material(mat)
    d.set_editor_property("decal_size", unreal.Vector(30, w / 2.0, h / 2.0))
    return a


def materials(v2=False):
    """v2: the block's set (D58), on M_WorldTri at SIZE2's scales, as MI2_*. The G0 street's MI_* are left as they are."""
    if not EAL.does_directory_exist(DIR):
        EAL.make_directory(DIR)
    parent = world_material2() if v2 else world_material()
    out = {}
    for name, (_, _, _, size, tint) in SURF.items():
        if v2:
            size, tint = SIZE2.get(name, size), TINT2.get(name, tint)
        path = f"{DIR}/MI2_{name}" if v2 else f"{DIR}/MI_{name}"
        mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
        if not mi:
            mi = tools.create_asset(path.rsplit("/", 1)[1], DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        if not mi:      # carrying on would build and save a level with no surfaces (it happened once, D58)
            raise RuntimeError(f"could not make or load {path}")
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
    loose_hem(unreal.load_asset("/Game/Fab/MetaHuman/Shirt_04/Materials/M_Shirt_04"))
    olive = flat_texture("T_Olive", (74, 77, 63))
    out["olive_top"] = garment_in("MI_OliveTop", "/Game/Fab/MetaHuman/Shirt_04/Materials/MI_Shirt_04", "BaseColor", olive)
    out["olive_legs"] = garment_in("MI_OliveLegs", "/Game/Fab/MetaHuman/Jeans/Materials/Jeans/M_btm_jeans_nrm", JEANS_COLOR_PARAM, olive)
    return out


# Where "along the street" and "out from the wall" point in the world: (origin x, origin y, degrees). None = along X, out
# on Y, as the G0 street is built. A block with walls facing four ways sets this per wall and calls the same helpers.
FRAME = None


PLACED = []     # every actor place() has made, in order: a caller can take a slice to treat several parts as one thing


def place(mesh, mat, center, scale, pitch=0.0, yaw=0.0, roll=0.0):
    if FRAME:
        ox, oy, deg = FRAME
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        center = (ox + center[0] * c - center[1] * s, oy + center[0] * s + center[1] * c, center[2])
        yaw += deg
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*center), unreal.Rotator(roll, pitch, yaw))
    PLACED.append(a)
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    if mat:
        c.set_material(0, mat)
    a.set_actor_scale3d(unreal.Vector(*scale))
    return a


def box(mat, center, size, pitch=0.0, yaw=0.0, roll=0.0):
    scale = (size[0] / 100.0, size[1] / 100.0, size[2] / 100.0)
    if DISP is not None and mat is not None and min(size) >= DISP_MIN_CM and abs(pitch) < 0.01 and abs(roll) < 0.01:
        d = DISP.get(mat.get_path_name())
        turn = (yaw + (FRAME[2] if FRAME else 0.0)) % 90.0
        if d and min(turn, 90.0 - turn) < 0.01:
            a = place(nanite_cube(), d, center, scale, pitch, yaw, roll)
            # the streamer sizes mips from the cube's own UVs times its scale; a world-space mapping ignores both
            a.static_mesh_component.set_editor_property("streaming_distance_multiplier", max(1.0, *scale))
            return a
    return place(CUBE, mat, center, scale, pitch, yaw, roll)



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


def facade(M, mat, yw, n, x0, x1, h, bay=340, shops=("shut", "dark"), balconies=False, depth=1400, parapet=True, exact=False, roof=True,
           breaches=()):
    """A street front: ground floor of shutters, doors and shop glass, upper floors of cut-in windows, a solid core behind.
    The roof deck sits at 400 + floors * 330. parapet=False leaves a low kerb, so a camera on the roof sees the street.
    exact=True makes the wall exactly h tall, stretching the upper floors to fit (the sim's buildings have their own
    heights); roof=False leaves the parapet, deck and roof plant to the caller.
    breaches: shell holes through the wall, each (x, z, radius, half, phase1, phase2) in the wall's own plane (D65). Inside
    `half` of one the wall is laid as bricks, so the hole has a stepped, broken edge; the ring round it is bare brick where
    the render came off; a window the hole swallows is not built. With none, the wall is exactly what it always was."""
    t, ground, floor_h, win_w, win_h, sill = 40, 400, 330, 135, 190, 90
    count = max(1, int((x1 - x0) // bay))
    bay = (x1 - x0) / count
    pier = bay - win_w
    floors = int((h - ground) // floor_h)
    if exact:
        floors = int((h - ground) // 300)
        floor_h = (h - ground) / floors if floors else 0
    brick = M.get("brick", M["rust"])

    def edge(b, th):
        return b[2] * (0.84 + 0.2 * math.sin(3 * th + b[4]) + 0.1 * math.sin(5 * th + b[5]))

    def lost(b, x, z, grow=0.0):
        return math.hypot(x - b[0], z - b[1]) < edge(b, math.atan2(z - b[1], x - b[0])) + grow

    def bricks(b, c0, c1, za, zb):
        """This piece of wall, c0..c1 by za..zb, in courses 9 high and bricks 24 long: gone inside the hole, bare brick
        set back in a ring round it, render beyond that (laid in runs, so it is not thousands of boxes)."""
        CH, BL = 9.0, 24.0
        rnd = random.Random(int(b[0] * 7 + b[1] * 13 + c0 + za))
        row = int(math.floor(za / CH))
        while row * CH < zb:
            z0_, z1_ = max(za, row * CH), min(zb, row * CH + CH)
            row += 1
            if z1_ - z0_ < 0.5:
                continue
            zc_ = (z0_ + z1_) / 2
            col = int(math.floor(c0 / BL - (0.5 if row % 2 else 0.0)))
            run = None
            while True:
                xs = (col + (0.5 if row % 2 else 0.0)) * BL
                col += 1
                if xs >= c1:
                    break
                a0, a1 = max(c0, xs), min(c1, xs + BL)
                if a1 - a0 < 0.5:
                    continue
                xm = (a0 + a1) / 2
                if lost(b, xm, zc_) or (lost(b, xm, zc_, 16) and rnd.random() < 0.45):
                    kind = None
                elif lost(b, xm, zc_, 42 + 14 * math.sin(xm / 31.0 + zc_ / 17.0)):
                    kind = "brick"
                else:
                    kind = "render"
                if kind != "render" and run:
                    wbox(mat, (run[0] + run[1]) / 2, yw - n * t / 2, zc_, run[1] - run[0], t, z1_ - z0_)
                    run = None
                if kind == "render":
                    run = [run[0] if run else a0, a1]
                elif kind == "brick":
                    out = rnd.choice((0, 0, 0, 0, 3, 9))       # a few knocked proud of the rest
                    wbox(brick, xm, yw - n * (t / 2 + 3 - out), zc_, a1 - a0 - 1.2, t - 6, z1_ - z0_ - 1.2, yaw=rnd.uniform(-9, 9) if out else 0.0)
            if run:
                wbox(mat, (run[0] + run[1]) / 2, yw - n * t / 2, zc_, run[1] - run[0], t, z1_ - z0_)

    def wall(xc, lx, zc, lz):
        xa, xb, za, zb = xc - lx / 2, xc + lx / 2, zc - lz / 2, zc + lz / 2
        hits = [b for b in breaches if xa < b[0] + b[3] and xb > b[0] - b[3] and za < b[1] + b[3] and zb > b[1] - b[3]]
        if not hits:
            wbox(mat, xc, yw - n * t / 2, zc, lx, t, lz)
            return
        cuts = sorted({xa, xb} | {min(max(b[0] - b[3], xa), xb) for b in hits} | {min(max(b[0] + b[3], xa), xb) for b in hits})
        for c0, c1 in zip(cuts, cuts[1:]):
            if c1 - c0 < 0.5:
                continue
            mid = (c0 + c1) / 2
            zone = next((b for b in hits if b[0] - b[3] <= mid <= b[0] + b[3]), None)
            if zone is None:
                wbox(mat, mid, yw - n * t / 2, zc, c1 - c0, t, lz)
            else:
                bricks(zone, c0, c1, za, zb)

    def swallowed(x, z):
        return any(math.hypot(x - b[0], z - b[1]) < b[2] * 0.95 for b in breaches)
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
            if swallowed((w0 + w1) / 2, z0 + sill + win_h / 2):
                continue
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
    if exact and floors == 0 and h > ground:       # a single storey taller than its shopfronts: plain wall above them
        wall((x0 + x1) / 2, x1 - x0, (ground + h) / 2, h - ground)
    # solid core behind the rooms; parapet, cornice and deck
    gaps = sorted((b[0] - b[6] / 2, b[0] + b[6] / 2, b[7], b[8]) for b in breaches if len(b) > 8)
    if not gaps:
        wbox(mat, (x0 + x1) / 2, yw - n * (t + 48 + depth / 2), h / 2, x1 - x0, depth, h)
    else:       # left open behind each hole, across the room's width and its floor's height
        xs = sorted({x0, x1} | {g[0] for g in gaps} | {g[1] for g in gaps})
        for xa, xb in zip(xs, xs[1:]):
            g = next((g for g in gaps if g[0] <= (xa + xb) / 2 <= g[1]), None)
            for za, zb in (((0, h),) if g is None else ((0, g[2]), (g[3], h))):
                if xb - xa > 0.5 and zb - za > 0.5:
                    wbox(mat, (xa + xb) / 2, yw - n * (t + 48 + depth / 2), (za + zb) / 2, xb - xa, depth, zb - za)
    # a downpipe at each end, the gable's one feature
    for xe, s in ((x0, -1), (x1, 1)):
        rod(M["rust"], (xe + s * 7, yw - n * 70, 0), (xe + s * 7, yw - n * 70, h - 20), 9)
    if not roof:
        return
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

    def rest(px, py, z):
        # Only the middle of a pile stands tall, so nothing hangs in the air at its edge.
        return max(3.0, z * (1.0 - min(1.0, math.hypot(px - x, py - y) / r)))
    for _ in range(n):
        px, py = spot()
        box(M["broken"], (px, py, rest(px, py, RNG.uniform(4, 30))), (RNG.uniform(18, 85), RNG.uniform(12, 55), RNG.uniform(6, 22)),
            pitch=RNG.uniform(-35, 35), yaw=RNG.uniform(0, 180), roll=RNG.uniform(-35, 35))
    for _ in range(n * 2):
        px, py = spot()
        box(M["block"], (px, py, rest(px, py, RNG.uniform(3, 34))), (22, 10, 7), pitch=RNG.uniform(-50, 50), yaw=RNG.uniform(0, 180), roll=RNG.uniform(-50, 50))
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
    # Two directional lights: say which one forward shading and fog use, or the main view prints a warning over the game.
    sc.set_editor_property("forward_shading_priority", 1)
    bc.set_editor_property("forward_shading_priority", 0)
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


def figure(build, loc, heading, seq, speed=0.0, start=0.0, tags=(), shirt=None, trousers=None, shaved=False, head_mesh=None, head_offset=None, rifle=None):
    """A walker carrying a MetaHuman blueprint; the walker drives and dresses it on its first tick."""
    w = eas.spawn_actor_from_class(WALKER, unreal.Vector(*loc), unreal.Rotator(0, 0, heading))
    w.set_editor_property("speed", speed)
    w.set_editor_property("anim", seq)
    w.set_editor_property("start_time", start)
    w.set_editor_property("shaved", shaved)
    if shirt:
        w.set_editor_property("shirt_material", shirt)
    if trousers:
        w.set_editor_property("trousers_material", trousers)
    if head_mesh:
        w.set_editor_property("helmet_mesh", head_mesh)
        w.set_editor_property("helmet_offset", head_offset)
    if rifle:
        w.set_editor_property("rifle_mesh", rifle)
        w.set_editor_property("rifle_offset", RIFLE_OFFSET)
    if tags:
        w.set_editor_property("tags", [unreal.Name(t) for t in tags])
    cls = unreal.load_class(None, f"/Game/Cast/Built/{build}/BP_{build}.BP_{build}_C")
    a = eas.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(0, 0, heading - 90))    # the blueprint faces its +Y
    kw = unreal.AttachmentRule.KEEP_WORLD
    a.attach_to_actor(w, "", kw, kw, kw, False)
    return w
