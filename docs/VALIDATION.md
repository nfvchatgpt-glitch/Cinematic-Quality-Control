# Validation report — v0.2.0

The original archives passed ZIP CRC checks. Their shared source trees matched byte-for-byte before testing. The 10 existing unittest cases were rerun successfully on 1 December 2026 in an isolated Linux environment: Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, OpenCV 4.13.0 and FFmpeg 7.1.5. Runtime: 8.512 seconds.

Covered: base QC/export comparison, reference-audio shift and silence, read-only Resolve API mock, hash-checked report merge, visual cache pipeline, drift mathematics, synthetic local residual/motion, marker plan and embedding offset mathematics.

Not validated in this run: actual SyncNet inference with external weights, GPU/CUDA, live Resolve, Windows installation, host plugin installation, performance on real-world film datasets or detection precision/recall. The project is not certified for unattended final delivery.

Original results: [test-results.txt](../cinematic-quality-control/references/test-results.txt).
