"""Modal (resonance) FEM study of STEP parts, open source only: OCP reads the STEP, fTetWild meshes, scikit-fem + scipy solve.
Rerun: <venv>/bin/python -I modal_fem.py --work <scratch dir> --out <result dir> old=<old.step> ribs=<new.step>   (first name = reference)
venv: python3 -m venv <venv>; pip install cadquery-ocp wildmeshing scikit-fem scipy numpy matplotlib pillow. Rewrites modes.txt, PNGs, GIFs in --out.
"""
import argparse, os, sys, time, glob
import numpy as np

E, NU, RHO = 2.0e9, 0.39, 1020.0          # printed ABS, the SolidWorks library values (Pa, -, kg/m3)
KNOCK = [167, 233, 358, 425, 467]         # Hz, microphone knock test on the assembled feeder (old part)
H_MM, H_FINE_MM = 3.5, 2.8                # target tetra edge, and the finer one of the convergence check
NMODES = 10                               # elastic modes per case
RING_R = 26.0                             # mm, boundary condition "ring": bed nodes inside this circle about X=0, Z=0
PLATE_Y = 4.2                             # mm, nodes at or below this height count as the plate
MAIN = 'free'                             # boundary condition of the GIFs and the plate maps


def step_surface(path):
    """STEP -> (vertices mm, triangles, CAD volume mm3). Triangles are per face (a soup), fTetWild accepts that."""
    from OCP.STEPControl import STEPControl_Reader
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    r = STEPControl_Reader()
    if int(r.ReadFile(path)) != 1:
        sys.exit('cannot read ' + path)
    r.TransferRoots()
    sh = r.OneShape()
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(sh, g)
    BRepMesh_IncrementalMesh(sh, 0.02, False, 0.2, True)
    V, F, n = [], [], 0
    e = TopExp_Explorer(sh, TopAbs_FACE)
    while e.More():
        f = TopoDS.Face(e.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            sys.exit('a face has no triangulation in ' + path)
        tr = loc.Transformation()
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(tr)
            V.append((p.X(), p.Y(), p.Z()))
        for i in range(1, tri.NbTriangles() + 1):
            a, b, c = tri.Triangle(i).Get()
            if f.Orientation() == TopAbs_REVERSED:
                b, c = c, b                               # outward normals everywhere: the inside test needs them
            F.append((n + a - 1, n + b - 1, n + c - 1))
        n += tri.NbNodes()
        e.Next()
    return np.array(V), np.array(F, dtype=np.int32), g.Mass()


def tet_mesh(path, h_mm, cache):
    """Tetra mesh (points mm (N,3), tets (M,4)) of a STEP file, cached in an npz."""
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(path):
        d = np.load(cache)
        return d['p'], d['t'], float(d['cadvol']), float(d['secs'])
    import wildmeshing as wm
    V, F, cadvol = step_surface(path)
    diag = np.linalg.norm(V.max(0) - V.min(0))
    t0 = time.time()
    surf = {'V': V, 'vertex_attributes': {}, 'cells': {'triangle': {'connectivity': F, 'attributes': {}}}}
    out, rep = wm.tetwild({'application': 'tetwild', 'input': ['s'], 'filter': 'input', 'length_rel': h_mm / diag, 'eps_rel': 0.05 / diag,
                           'num_threads': 4, 'write_vtu': False, 'output': os.path.join(os.path.dirname(cache), 'tetwild_out')}, {'s': surf})
    p, t = out['mesh']['V'], out['mesh']['cells']['tetrahedron']['connectivity']
    p, t = np.asarray(p, float), np.asarray(t, np.int64)
    used = np.unique(t)                                   # drop unused points
    idx = -np.ones(len(p), np.int64); idx[used] = np.arange(len(used))
    p, t = p[used], idx[t]
    vol = np.einsum('ij,ij->i', np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), p[t[:, 3]] - p[t[:, 0]])
    t[vol < 0] = t[vol < 0][:, [0, 2, 1, 3]]              # all positive
    secs = time.time() - t0
    np.savez(cache, p=p, t=t, cadvol=cadvol, secs=secs)
    return p, t, cadvol, secs


def assemble(p_mm, t):
    from skfem import MeshTet, Basis, ElementVector, ElementTetP2, BilinearForm
    from skfem.helpers import dot
    from skfem.models.elasticity import linear_elasticity, lame_parameters
    mesh = MeshTet(np.ascontiguousarray(p_mm.T * 1e-3), np.ascontiguousarray(t.T))
    basis = Basis(mesh, ElementVector(ElementTetP2()))
    K = linear_elasticity(*lame_parameters(E, NU)).assemble(basis)

    @BilinearForm
    def mass(u, v, w):
        return RHO * dot(u, v)
    return mesh, basis, K.tocsc(), mass.assemble(basis).tocsc()


def fixed_dofs(basis, bc):
    x, y, z = basis.doflocs * 1e3
    if bc == 'free':
        return np.zeros(0, np.int64)
    if bc == 'ring':
        return np.where((y < 1e-3) & (x * x + z * z < RING_R ** 2))[0]
    sys.exit('unknown boundary condition ' + bc)


def solve(basis, K, M, bc, cache, meshfile, n=NMODES):
    """-> (all frequencies Hz incl. rigid ones, elastic frequencies, elastic vectors (ndof, n), seconds). Cached per mesh + material."""
    from scipy.sparse.linalg import eigsh
    key = np.array([E, NU, RHO, n, RING_R])
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(meshfile):
        d = np.load(cache)
        if np.array_equal(d['key'], key):
            return d['fall'], d['f'], d['X'], float(d['secs'])
    t0 = time.time()
    D = fixed_dofs(basis, bc)
    I = np.setdiff1d(np.arange(K.shape[0]), D)
    nrig = 6 if bc == 'free' else 0
    sigma = -(2 * np.pi * 30.0) ** 2                      # negative shift: K - sigma M stays positive definite
    w2, x = eigsh(K[I][:, I], k=n + nrig, M=M[I][:, I], sigma=sigma, which='LM')
    o = np.argsort(w2); w2, x = w2[o], x[:, o]
    f = np.sign(w2) * np.sqrt(np.abs(w2)) / (2 * np.pi)
    X = np.zeros((K.shape[0], n)); X[I] = x[:, nrig:]
    np.savez(cache, key=key, fall=f, f=f[nrig:], X=X, secs=time.time() - t0)
    return f, f[nrig:], X, time.time() - t0


def vertex_disp(basis, x):
    return x[basis.nodal_dofs]                            # (3, nverts)


def antinodes(p_mm, u):
    """Largest |uy| on the plate and the next local maximum at least 25 mm away -> [(X, Z, uy relative)]."""
    pl = np.where(p_mm[:, 1] <= PLATE_Y)[0]
    xz, uy = p_mm[pl][:, [0, 2]], u[1, pl]
    a = np.abs(uy); i = int(np.argmax(a)); out = [(xz[i, 0], xz[i, 1], 1.0)]
    far = np.where(np.linalg.norm(xz - xz[i], axis=1) >= 25)[0]
    for j in far[np.argsort(-a[far])]:
        near = np.linalg.norm(xz - xz[j], axis=1) < 12
        if a[j] >= a[near].max() * 0.999 and a[j] > 0.25 * a[i]:   # a real local peak, not the first one's slope
            out.append((xz[j, 0], xz[j, 1], uy[j] / uy[i])); break
    return out


def plate_share(p_mm, u):
    """Share of the plate's motion that is out of plane (Y): 1 = pure bending/twist, small = in-plane or wall mode."""
    pl = p_mm[:, 1] <= PLATE_Y
    return float((u[1, pl] ** 2).sum() / (u[:, pl] ** 2).sum())


def bed_tris(mesh, p_mm):
    f = mesh.facets[:, mesh.boundary_facets()].T
    return f[p_mm[f][:, :, 1].max(1) < 1e-3]


def plate_png(name, mesh, p_mm, basis, f, X, path):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.tri import Triangulation
    tris = bed_tris(mesh, p_mm)
    tri = Triangulation(p_mm[:, 0], -p_mm[:, 2], tris)
    fig, axs = plt.subplots(2, 3, figsize=(16, 10.5), sharex=True, sharey=True)
    for k, ax in enumerate(axs.flat):
        u = vertex_disp(basis, X[:, k]); an = antinodes(p_mm, u)
        uy = u[1] / np.abs(u[1, p_mm[:, 1] <= PLATE_Y]).max()
        cs = ax.tricontourf(tri, uy, levels=np.linspace(-1, 1, 21), cmap='RdBu_r', extend='both')
        ax.tricontour(tri, uy, levels=[0], colors='k', linewidths=1.2)
        for j, (x, z, s) in enumerate(an):
            ax.plot(x, -z, 'k*' if j == 0 else 'k^', ms=13 if j == 0 else 9, mfc='yellow')
            ax.annotate('X %.0f, Z %.0f' % (x, z), (x, -z), textcoords='offset points', xytext=(6, 6), fontsize=8)
        ax.set_title('%s  %s  mode %d: %.0f Hz' % (name, MAIN, k + 1, f[k]))
        ax.set_aspect('equal'); ax.grid(alpha=0.3)
        ax.set_xlim(-50, 110); ax.set_ylim(-50, 118)
    for ax in axs[1]: ax.set_xlabel('X, mm')
    for ax in axs[:, 0]: ax.set_ylabel('-Z, mm')
    fig.suptitle('%s: plate (bed face) Y displacement per mode, each scaled to its own largest; black line = nodal line (no Y motion), '
                 'star = largest, triangle = second antinode' % name, fontsize=11)
    fig.tight_layout(rect=(0, 0, 0.93, 0.97))
    fig.colorbar(cs, cax=fig.add_axes((0.945, 0.15, 0.012, 0.7)), label='Y displacement, relative')
    fig.savefig(path, dpi=80); plt.close(fig)


def mode_gif(name, mesh, p_mm, u, freq, k, path, frames=20):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    from PIL import Image
    import io
    tris = mesh.facets[:, mesh.boundary_facets()].T
    u = u.T * (8.0 / np.linalg.norm(u, axis=0).max())      # largest displacement drawn as 8 mm
    mag = np.linalg.norm(u, axis=1)[tris].mean(1) / 8.0
    cmap = plt.get_cmap('turbo')
    nrm = np.cross(p_mm[tris[:, 1]] - p_mm[tris[:, 0]], p_mm[tris[:, 2]] - p_mm[tris[:, 0]])
    nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12
    light = 0.6 + 0.4 * np.abs(nrm @ np.array([0.3, 0.9, 0.3]))    # a little shading so walls read
    col = cmap(mag); col[:, :3] *= light[:, None]
    imgs = []
    fig = plt.figure(figsize=(6.4, 4.8), dpi=100)
    for i in range(frames):
        fig.clf()
        ax = fig.add_subplot(projection='3d')
        q = p_mm + u * np.sin(2 * np.pi * i / frames)
        q = np.c_[q[:, 0], -q[:, 2], q[:, 1]]             # plot axes X, -Z, Y(up): right-handed, plan as in deck_ribs_plan.png
        ax.add_collection3d(Poly3DCollection(q[tris], facecolors=col, edgecolors='none'))
        ax.set_xlim(-45, 105); ax.set_ylim(-45, 112); ax.set_zlim(-20, 40)
        ax.set_box_aspect((150, 157, 60)); ax.view_init(elev=38, azim=-62)
        ax.set_xlabel('X'); ax.set_ylabel('-Z'); ax.set_zticks([])
        ax.set_title('%s, %s: mode %d, %.0f Hz (shape exaggerated)' % (name, MAIN, k + 1, freq), fontsize=10)
        fig.subplots_adjust(0, 0, 1, 0.95)
        b = io.BytesIO(); fig.savefig(b, format='png'); b.seek(0)
        imgs.append(Image.open(b).convert('RGB').quantize(64, dither=Image.Dither.NONE))
    plt.close(fig)
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=50, loop=0, optimize=True)


def compare_png(names, res, path):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    bcs = list(res[names[0]]['f'])
    fig, axs = plt.subplots(1, len(bcs), figsize=(7 * len(bcs), 5.5), sharey=True)
    for ax, bc in zip(np.atleast_1d(axs), bcs):
        n = np.arange(1, NMODES + 1); w = 0.8 / len(names)
        for i, (nm, c) in enumerate(zip(names, ['#4c72b0', '#dd8452', '#55a868'])):
            ax.bar(n + (i - (len(names) - 1) / 2) * w, res[nm]['f'][bc], w, label=nm, color=c)
        for kf in KNOCK:
            ax.axhline(kf, color='k', ls='--', lw=0.8)
            ax.text(NMODES + 0.55, kf, '%d' % kf, va='center', fontsize=8)
        ax.set_title('boundary condition: ' + BC_TEXT[bc][0]); ax.set_xlabel('elastic mode number'); ax.set_xticks(n)
        ax.grid(axis='y', alpha=0.3); ax.legend(loc='upper left')
    np.atleast_1d(axs)[0].set_ylabel('frequency, Hz')
    fig.suptitle('Lower deck, bare part, FEM modes (ABS E 2.0 GPa, nu 0.39, 1020 kg/m3). '
                 'Dashed: knock-test tones of the assembled feeder (old part), not expected to match a bare part', fontsize=10)
    fig.tight_layout(); fig.savefig(path, dpi=90); plt.close(fig)


BC_TEXT = {'free': ('free-free', 'no supports; the 6 rigid-body modes are skipped'),
           'ring': ('ring footprint fixed', 'bed-face nodes (Y = 0) within %.0f mm of X=0, Z=0 fixed in X, Y, Z. '
                    'A SIMPLIFICATION chosen for the study, not the real mounting' % RING_R)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--work', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--no-gifs', action='store_true'); ap.add_argument('--no-conv', action='store_true')
    ap.add_argument('parts', nargs='+', help='name=file.step')
    a = ap.parse_args()
    parts = [s.split('=', 1) for s in a.parts]; names = [n for n, _ in parts]
    os.makedirs(a.work, exist_ok=True)
    import scipy, skfem, matplotlib, PIL, OCP
    from importlib.metadata import version
    L = ['Lower deck modal (resonance) study, FEM on Linux - written by modal_fem.py on ' + time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), '',
         'TOOLS (all computed here, no SolidWorks)',
         '  Python %s, cadquery-ocp %s (OpenCASCADE: STEP read, surface triangles, CAD volume),' % (sys.version.split()[0], version('cadquery-ocp')),
         '  wildmeshing %s (fTetWild tetra mesher; gmsh has no aarch64 wheel on PyPI or gmsh.info),' % version('wildmeshing'),
         '  scikit-fem %s, scipy %s (eigsh shift-invert, SuperLU, shift at -(2 pi 30 Hz)^2), numpy %s, matplotlib %s, pillow %s'
         % (version('scikit-fem'), scipy.__version__, np.__version__, matplotlib.__version__, PIL.__version__), '',
         'MATERIAL  printed ABS, linear elastic, isotropic: E = %.2e Pa, Poisson %.2f, density %.0f kg/m3' % (E, NU, RHO),
         '  (the values SolidWorks\' library gave, 0.394 rounded to 0.39). A printed part is less stiff and less dense than',
         '  solid ABS and not isotropic, so absolute frequencies are indicative; the comparison between versions is the point.', '',
         'ELEMENTS  10-node (second order, P2) tetrahedra on straight-sided tetras, target edge %.1f mm, fTetWild envelope 0.05 mm' % H_MM, '',
         'BOUNDARY CONDITIONS']
    for bc, (t, d) in BC_TEXT.items():
        L.append('  %-5s %s: %s' % (bc, t, d))
    L += ['', 'MESH AND MASS', '  %-6s %8s %8s %8s  %10s %10s %7s  %9s %9s' % ('part', 'nodes', 'tetras', 'dofs', 'CAD mm3', 'mesh mm3', 'diff', 'CAD kg', 'mesh kg')]
    res = {}
    for name, path in parts:
        mf = os.path.join(a.work, '%s_h%.1f.npz' % (name, H_MM))
        p, t, cadvol, msecs = tet_mesh(path, H_MM, mf)
        mesh, basis, K, M = assemble(p, t)
        if K.shape[0] > 3 * 400000:
            sys.exit('mesh too large')
        one = np.zeros(K.shape[0]); one[basis.nodal_dofs[1]] = 1; one[basis.edge_dofs[1]] = 1   # unit Y translation
        mkg = float(one @ (M @ one)); mvol = mkg / RHO * 1e9
        L.append('  %-6s %8d %8d %8d  %10.0f %10.0f %+6.2f%%  %9.4f %9.4f   (%s, meshed in %.0f s)'
                 % (name, K.shape[0] // 3, t.shape[0], K.shape[0], cadvol, mvol, 100 * (mvol / cadvol - 1), cadvol * 1e-9 * RHO, mkg, os.path.basename(path), msecs))
        r = res[name] = dict(f={}, rigid=None, X=None, mesh=mesh, basis=basis, p=p, secs={})
        for bc in BC_TEXT:
            fall, f, X, secs = solve(basis, K, M, bc, mf[:-4] + '_' + bc + '.npz', mf)
            r['f'][bc] = f; r['secs'][bc] = secs
            if bc == 'free': r['rigid'] = fall[:6]
            if bc == MAIN: r['X'] = X
            print(name, bc, np.round(f, 1), '%.0f s' % secs, flush=True)
        r['nfix'] = len(fixed_dofs(basis, 'ring')) // 3
        bt = p[bed_tris(mesh, p)]
        r['geo'] = (p.min(0), p.max(0), 0.5 * np.linalg.norm(np.cross(bt[:, 1] - bt[:, 0], bt[:, 2] - bt[:, 0]), axis=1).sum())
    L += ['  mesh mass = sum of the mass matrix for a unit translation', '']
    L += ['GEOMETRY as meshed (mm): compare these before reading a frequency change as the effect of one feature']
    for n in names:
        lo, hi, area = res[n]['geo']
        L.append('  %-6s X %.1f..%.1f  Y %.1f..%.1f  Z %.1f..%.1f   bed face (Y = 0) area %.0f mm2' % (n, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], area))
    L.append('')
    L += ['FREE-FREE CHECK: the 6 rigid-body modes must be near 0 Hz (negative = below zero within rounding)']
    for n in names:
        L.append('  %-6s %s Hz' % (n, ' '.join('%.3f' % v for v in res[n]['rigid'])))
    L += ['  ring: fixed nodes ' + ', '.join('%s %d' % (n, res[n]['nfix']) for n in names), '']
    for bc in BC_TEXT:
        L += ['MODE FREQUENCIES, Hz - %s (solve %s)' % (BC_TEXT[bc][0], ', '.join('%s %.0f s' % (n, res[n]['secs'][bc]) for n in names)),
              '  mode ' + ''.join('%9s' % n for n in names) + ('   %s/%s' % (names[-1], names[0]) if len(names) > 1 else '')]
        for k in range(NMODES):
            L.append('  %4d ' % (k + 1) + ''.join('%9.1f' % res[n]['f'][bc][k] for n in names)
                     + ('   %5.2f' % (res[names[-1]]['f'][bc][k] / res[names[0]]['f'][bc][k]) if len(names) > 1 else ''))
        L += ['  The ratio compares modes of the same NUMBER; the shapes of equal numbers need not be the same.', '']
    L += ['KNOCK TEST for comparison: tones at %s Hz, long ring.' % ', '.join(map(str, KNOCK)),
          '  Measured with a microphone on the ASSEMBLED feeder (old part, with motor, board, other shells screwed on), so they',
          '  are not expected to match the modes of a bare part: added mass lowers, screwed-on parts raise the frequencies.', '']
    L += ['WHERE EACH MODE MOVES (%s, first 6 elastic modes; plate = nodes with Y <= %.1f mm; STEP coordinates, mm)' % (BC_TEXT[MAIN][0], PLATE_Y),
          '  antinode 1 = largest out-of-plane (Y) displacement on the plate; antinode 2 = the next local peak at least 25 mm away',
          '  (its Y displacement relative to antinode 1: + moves with it, - against it). "Y share" = part of the plate\'s motion that is out of plane.',
          '  Maps with the nodal lines: <part>_plate_modes.png']
    for n in names:
        r = res[n]
        for k in range(6):
            u = vertex_disp(r['basis'], r['X'][:, k]); an = antinodes(r['p'], u)
            s = '  %-5s mode %d %7.1f Hz  antinode 1 at X %6.1f, Z %6.1f' % (n, k + 1, r['f'][MAIN][k], an[0][0], an[0][1])
            s += ('; antinode 2 at X %6.1f, Z %6.1f (%+.2f)' % an[1]) if len(an) > 1 else '; no second antinode'
            L.append(s + '; Y share %.2f' % plate_share(r['p'], u))
    L.append('')
    if not a.no_conv:
        name, path = parts[0]
        mf = os.path.join(a.work, '%s_h%.1f.npz' % (name, H_FINE_MM))
        p, t, cadvol, msecs = tet_mesh(path, H_FINE_MM, mf)
        mesh, basis, K, M = assemble(p, t)
        if K.shape[0] > 3 * 400000:
            sys.exit('fine mesh too large')
        _, ff, _, secs = solve(basis, K, M, 'free', mf[:-4] + '_free.npz', mf)
        fc = res[name]['f']['free']
        L += ['MESH CONVERGENCE CHECK (%s, free-free): target edge %.1f mm (%d nodes) against %.1f mm (%d nodes, %d tetras, solve %.0f s)'
              % (name, H_MM, res[name]['basis'].N // 3, H_FINE_MM, K.shape[0] // 3, t.shape[0], secs),
              '  mode   %.1f mm   %.1f mm   change' % (H_MM, H_FINE_MM)]
        for k in range(NMODES):
            L.append('  %4d %8.1f %8.1f   %+5.2f%%' % (k + 1, fc[k], ff[k], 100 * (fc[k] / ff[k] - 1)))
        L.append('')
        print('conv', np.round(ff, 1), flush=True)
    for f in glob.glob(os.path.join(a.out, '*_%s_mode[0-9]_*Hz.gif' % MAIN)):
        if os.path.basename(f).split('_')[0] in names:
            os.remove(f)                                   # this script's own earlier GIFs (the frequency is in the name)
    made = ['modes.txt', 'modes_compare.png']
    compare_png(names, res, os.path.join(a.out, 'modes_compare.png'))
    for n in names:
        r = res[n]
        plate_png(n, r['mesh'], r['p'], r['basis'], r['f'][MAIN], r['X'], os.path.join(a.out, n + '_plate_modes.png'))
        made.append(n + '_plate_modes.png')
        for k in range(0 if a.no_gifs else 4):
            g = '%s_%s_mode%d_%.0fHz.gif' % (n, MAIN, k + 1, r['f'][MAIN][k])
            mode_gif(n, r['mesh'], r['p'], vertex_disp(r['basis'], r['X'][:, k]), r['f'][MAIN][k], k, os.path.join(a.out, g))
            made.append(g); print(g, flush=True)
    L += ['FILES written by the script: ' + ', '.join(made),
          '  GIFs: %s, 4 lowest elastic modes, 20 frames, largest displacement drawn as 8 mm, colour = displacement magnitude' % BC_TEXT[MAIN][0],
          '  (blue none ... red largest), seen from above the ribbed face (+Y), plot axes X, -Z, Y up.', '']
    open(os.path.join(a.out, 'modes.txt'), 'w').write('\n'.join(L))
    print('\n'.join(L))


if __name__ == '__main__':
    main()
