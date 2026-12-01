#!/bin/bash
# R12 ordered-vs-assignment: gvlab PLANNING environment (user decision: planning on parity-checked hosts; verification stays on gvlab2).
# Same frozen checkpoints (sha-asserted, R10_STRICT) and code commit as g2env.sh; paths under the gvlab mirror of the gvlab2 workspace.
# GPU: the RTX 4090 with the most free memory at job start (both arms of a root share the process, hence the GPU).
W=/home/nav/r12/gqp/m/home/projects/long-horizon/naren_workspace/r12/ova
export PYG=/scratch/nav/approachb_final/venv/bin/python
export FIG3_BUNDLE=$W/bundle R6_FLOOR=final
export R7_ROOT=$W/models R7_CVAE_3D=$W/models/r7_task/3d/q2init_all_s1/model.pt R7_Q2_SCALERS_3D=$W/models/scalers_3d.json R10_STRICT=1
export R7_SHA_X_3D=d601b07de6aba9f1ad8a27bf87d7b159f30e13840b4c2f9e549a626beb23c4a6 R7_SHA_CVAE_3D=4ea33f79fde1b7c4170e2b00004975c2fe2bc4d7008c0ef8ee58fe192da72469
export R7_SHA_BASE_3D=d9f482ef2921a8eef0851f261f76953312aa466bd5843ea52a376d9af93a5059
export CUDA_VISIBLE_DEVICES=$(nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits | sort -t, -k2 -nr | head -1 | cut -d, -f1)
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1 R11_EXT=1 R11_MAX_INC=0
unset R10_PRIVATE R8B_ROSTER R10_PUBLIC
CFG=$W/code/approach_b_final/fig3_retarget/kgt3/reports/r10/comp_configs/main.json
P=$W/code/approach_b_final/fig3_retarget/kgt3/r12/ordered_vs_assign
