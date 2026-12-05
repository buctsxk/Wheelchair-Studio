"""Split the project's own wheelchair mesh into stationary frame and rotating rear wheels.
No third-party meshes are modified by this module.
"""
import numpy as np

def split_wheels(v, f):
    # The supplied chair uses coincident vertices rather than indexed seams.
    # Recover connected components by welding positions for classification only.
    _, inv = np.unique(np.round(v[:, :3], 5), axis=0, return_inverse=True)
    parent = np.arange(int(inv.max()) + 1)
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for t in inv[f[:, :3]]:
        for x in t[1:]: parent[find(x)] = find(t[0])
    ids = np.array([find(x) for x in inv])
    side = np.zeros(len(v), dtype=int)
    for i in np.unique(ids):
        mask = ids == i; q = v[mask, :3]; lo, hi = q.min(0), q.max(0)
        # O3D order X right, Y up, Z forward. Tire, rim, push rim, spokes and hub.
        if (lo[1] >= .009 and hi[1] <= .611 and lo[2] >= -.491 and hi[2] <= .111
                and (lo[0] > .25 or hi[0] < -.25)):
            side[mask] = 1 if hi[0] < 0 else 2
    cls = side[f[:, 0]]
    assert np.all(side[f[:, :3]] == cls[:, None]), 'Mixed wheel/frame triangle'
    parts = []
    for i in range(3):
        ff = f[cls == i].copy(); used = np.unique(ff[:, :3]); remap = np.zeros(len(v), dtype=int)
        remap[used] = np.arange(len(used)); ff[:, :3] = remap[ff[:, :3]]
        if not len(ff): raise ValueError('Wheelchair model does not match the known project wheel geometry')
        parts.append((v[used].copy(), ff))
    return parts


def prefix(slot): return 'WCU_' if slot == 1 else f'WCU_b{slot}_'


def model_block(template, name, vis, slot, click=False, wheel=None):
    p=prefix(slot)
    block=template.replace('b65_chair_1.o3d',name).replace('B01_style_visible1',vis).replace('B01_',p)
    if click:
        block=block.replace('[visible]',f'[mouseevent]\n{p}select\n\n[visible]',1)
    if wheel:
        # anim_rot about model-space X through the hub, before passenger pose transforms.
        cx=-.285 if wheel=='L' else .285
        spin=f'[newanim]\norigin_trans\n{cx}\n-0.19\n0.31\nanim_rot\n{p}wheel{wheel}\n1\n\n'
        block=block.replace('[newanim]',spin+'[newanim]',1)
    return block
