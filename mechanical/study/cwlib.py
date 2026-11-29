"""SolidWorks Simulation (COSMOSWorks) helpers for the solidworks-mcp run_python tool.

Use inside run_python:  exec(open(r"C:\\hw\\feeder_try\\study\\cwlib.py").read())
Needs `sw` and `get` from the run_python scope.  Simulation objects publish no type info but
answer plain late binding by name (GetIDsOfNames): read zero-argument members with get(), pass
byref_int() / out_double() / out_bool() for [out] arguments.  mem("ICWStudy") and
enum("swsUnit_e") list the real member names and constants from cosworks.tlb (read with
LoadTypeLib only - never makepy/gencache).  Do NOT bind an object to the tlb's type info
(dynamic.Dispatch(raw, name, None, typeinfo)): on ICWMaterial and ICWMesh the members then came
out shifted by one (MaterialName read Category's slot), 2026-11-28.
"""
import pythoncom
import win32com.client

CW_DLL = r"C:\SOLIDW~4\SOLIDW~1\Simulation\cosworks.dll"
CW_TLB = r"C:\SOLIDW~4\SOLIDW~1\Simulation\cosworks.tlb"
_tl = pythoncom.LoadTypeLib(CW_TLB)
_SKIP = ("QueryInterface", "AddRef", "Release", "GetTypeInfoCount", "GetTypeInfo", "GetIDsOfNames", "Invoke")


def _ti(name):
    for i in range(_tl.GetTypeInfoCount()):
        if _tl.GetDocumentation(i)[0] == name:
            ti = _tl.GetTypeInfo(i)
            if ti.GetTypeAttr().typekind == pythoncom.TKIND_INTERFACE:
                try:
                    ti = ti.GetRefTypeInfo(ti.GetRefTypeOfImplType(-1))
                except pythoncom.com_error:
                    pass
            return ti
    raise KeyError(name)


def mem(name):
    """Member signatures of a cosworks.tlb interface."""
    ti = _ti(name)
    out = []
    for j in range(ti.GetTypeAttr().cFuncs):
        fd = ti.GetFuncDesc(j)
        n = ti.GetNames(fd.memid)
        if n[0] not in _SKIP:
            out.append("%s%s(%s)" % ({1: "", 2: "get ", 4: "put ", 8: "putref "}.get(fd.invkind, ""), n[0], ",".join(n[1:])))
    return out


def cosworks():
    """The Simulation add-in object; the first LoadAddIn after SolidWorks starts may return -1, the second 0."""
    for _ in range(3):
        try:
            return get(sw.GetAddInObject("SldWorks.Simulation"), "COSMOSWORKS")
        except pythoncom.com_error:
            print("LoadAddIn", sw.LoadAddIn(CW_DLL))
    raise RuntimeError("Simulation add-in does not load")


def study_manager():
    """(ICWModelDoc, ICWStudyManager) of the active document, plain late binding."""
    doc = get(cosworks(), "ActiveDoc")
    return doc, get(doc, "StudyManager")


def out_double():
    """An [out] double argument; read .value after the call."""
    return win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_R8, 0.0)


def out_bool():
    return win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BOOL, False)


def enum(name):
    """{constant name: value} of a cosworks.tlb enum, e.g. enum("swsAnalysisStudyType_e")."""
    for i in range(_tl.GetTypeInfoCount()):
        if _tl.GetDocumentation(i)[0] == name:
            ti = _tl.GetTypeInfo(i)
            out = {}
            for j in range(ti.GetTypeAttr().cVars):
                vd = ti.GetVarDesc(j)
                out[ti.GetNames(vd.memid)[0]] = vd.value
            return out
    raise KeyError(name)
