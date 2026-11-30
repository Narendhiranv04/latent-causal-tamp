# R12 DISCO runtime on gvlab2 (source with bash). Physics venv abf_v2/env3d (mujoco 3.16, numpy 2.2.6) + torch appended from abf_v3/envgpu.
W=/home/projects/long-horizon/naren_workspace/r12/disco
export PY=/home/projects/long-horizon/abf_v2/env3d/bin/python TORCH_SP=/home/projects/long-horizon/abf_v3/envgpu/lib/python3.13/site-packages
export DISCO_CODE=$W/disco_grid ABF_ROOT=/home/projects/long-horizon/naren_workspace/r10/baselines/analytical/empty_abf_root ABF_CODE=/home/projects/long-horizon/abf_v2/root/code
export DISCO_ROOT=$W/disco_root FIN3D_CODE=/home/projects/long-horizon/approachb_final_gen/final3d_v4/code FIN3D_SRC=/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass
export DISCO_H=12 DISCO_STOP=none DISCO_HFEAT=none MUJOCO_GL=disable CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export TMPDIR=$W/tmp XDG_CACHE_HOME=$W/tmp
