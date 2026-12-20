"""Build-time check: every homr model file is complete and opens."""
import glob, os
import homr, onnxruntime as ort

fs = glob.glob(os.path.join(os.path.dirname(homr.__file__), "**", "*.onnx"), recursive=True)
assert len(fs) >= 5, fs
for f in fs:
    ort.InferenceSession(f, providers=["CPUExecutionProvider"])
print("models ok:", len(fs))
