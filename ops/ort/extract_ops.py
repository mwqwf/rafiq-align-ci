#!/usr/bin/env python3
"""يستخرج العمليات المطلوبة من النموذجين: الأصل ثم المحسَّن (basic/extended/all) كي لا ينقص نواةٌ يولّدها المحسِّن وقت التشغيل."""
import sys, glob, os
import onnx, onnxruntime as ort

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
ops = {}  # (domain, opset) -> set(op)

def add_model(path):
    m = onnx.load(path)
    opsets = {o.domain or "ai.onnx": o.version for o in m.opset_import}
    def walk(g):
        for n in g.node:
            d = n.domain or "ai.onnx"
            ops.setdefault((d, opsets.get(d, 1)), set()).add(n.op_type)
            for a in n.attribute:
                if a.g.node: walk(a.g)
                for sg in a.graphs: walk(sg)
    walk(m.graph)

for p in sorted(glob.glob(f"{src}/*.onnx")):
    print("==", p)
    add_model(p)
    for lvl in ("ORT_ENABLE_BASIC", "ORT_ENABLE_EXTENDED", "ORT_ENABLE_ALL"):
        so = ort.SessionOptions()
        so.graph_optimization_level = getattr(ort.GraphOptimizationLevel, lvl)
        o = f"{out}/{os.path.basename(p)}.{lvl}.onnx"
        so.optimized_model_filepath = o
        ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
        add_model(o); os.remove(o)

with open(f"{out}/required_operators.config", "w") as f:
    f.write("# ops from Munsit + Hudhud (original + optimized graphs)\n")
    for (d, v), s in sorted(ops.items()):
        f.write(f"{d};{v};{','.join(sorted(s))}\n")
print({k: len(v) for k, v in ops.items()})
