export FIG3_BUNDLE=/home/naren/kgt3_runs/r13/lap/in/bundle R6_FLOOR=final R7_ROOT=/home/naren/kgt3_runs/r13/lap/in/models R7_CVAE_3D=/home/naren/kgt3_runs/r13/lap/in/models/r7_task/3d/q2init_all_s1/model.pt R7_Q2_SCALERS_3D=/home/naren/kgt3_runs/r13/lap/in/models/scalers_3d.json R10_STRICT=1
export R7_SHA_X_3D=d601b07de6aba9f1ad8a27bf87d7b159f30e13840b4c2f9e549a626beb23c4a6 R7_SHA_CVAE_3D=4ea33f79fde1b7c4170e2b00004975c2fe2bc4d7008c0ef8ee58fe192da72469 R7_SHA_BASE_3D=d9f482ef2921a8eef0851f261f76953312aa466bd5843ea52a376d9af93a5059
export FIG3_STORE=/home/naren/kgt3_runs/r13/lap/store R11_EXT=1 R11_MAX_INC=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES= R13_DEV=cpu
unset R10_PRIVATE R8B_ROSTER R10_PUBLIC
export KG=/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r12/approach_b_final/fig3_retarget/kgt3
export R13_KG=$KG R13_OVA=$KG/r12/ordered_vs_assign CFG=$KG/reports/r10/comp_configs/main.json PY=/home/naren/miniconda3/bin/python3
