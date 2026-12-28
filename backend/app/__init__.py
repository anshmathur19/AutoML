import os

# Render's free instance has 0.1 CPU but reports many cores, so the maths libraries
# would start many threads that fight each other. Must be set before numpy loads.
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(name, "1")
