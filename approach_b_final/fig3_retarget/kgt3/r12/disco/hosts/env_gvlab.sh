# R12 DISCO runtime on gvlab (source with bash). Physics venv = the frozen DISCO venv (torch 2.5.1, mujoco 3.16, numpy 2.2.6).
W=/home/nav/r12/disco
export PY=/scratch/nav/disco_grid/venv/bin/python DISCO_CODE=$W/disco_grid ABF_ROOT=/scratch/nav/approachb_final ABF_CODE=/scratch/nav/approachb_final/code
export DISCO_ROOT=$W/disco_root FIN3D_CODE=/home/nav/approachb_final_gen/final3d_v4/code FIN3D_SRC=/home/nav/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass
export DISCO_H=12 DISCO_STOP=none DISCO_HFEAT=none MUJOCO_GL=disable CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P0T=/scratch/nav/disco_grid/runs/p0/3d/s{seed}/model.pt
