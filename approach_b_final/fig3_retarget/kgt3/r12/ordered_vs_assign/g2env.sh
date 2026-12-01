#!/bin/bash
# R12 ordered-vs-assignment: gvlab2 environment (sourced by every queue job).  Frozen R11/R10 3D checkpoints (sha-asserted under R10_STRICT),
# planning env abf_v3/envgpu (torch cu130, RTX 5090), physics env abf_v2/env3d + final3d_v4 teacher (unchanged R11_EXT_12 verifier).
W=/home/projects/long-horizon/naren_workspace/r12/ova
export PYG=/home/projects/long-horizon/abf_v3/envgpu/bin/python PY3D=/home/projects/long-horizon/abf_v2/env3d/bin/python
export FIG3_BUNDLE=$W/bundle R6_FLOOR=final
export R7_ROOT=$W/models R7_CVAE_3D=$W/models/r7_task/3d/q2init_all_s1/model.pt R7_Q2_SCALERS_3D=$W/models/scalers_3d.json R10_STRICT=1
export R7_SHA_X_3D=d601b07de6aba9f1ad8a27bf87d7b159f30e13840b4c2f9e549a626beb23c4a6 R7_SHA_CVAE_3D=4ea33f79fde1b7c4170e2b00004975c2fe2bc4d7008c0ef8ee58fe192da72469
export R7_SHA_BASE_3D=d9f482ef2921a8eef0851f261f76953312aa466bd5843ea52a376d9af93a5059
export FIN3D_CODE=/home/projects/long-horizon/approachb_final_gen/final3d_v4/code
export FIN3D_SRC=/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass
export FIG3_STORE=$W/store R11_EXT=1 R11_MAX_INC=0
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1
unset R10_PRIVATE R8B_ROSTER R10_PUBLIC
CFG=$W/code/approach_b_final/fig3_retarget/kgt3/reports/r10/comp_configs/main.json
P=$W/code/approach_b_final/fig3_retarget/kgt3/r12/ordered_vs_assign
mkdir -p $FIG3_STORE
