# R12 DISCO runtime on Blackwell (source with bash). Physics venv_phys (mujoco 3.16, numpy 2.2.6) + torch appended from venv.
W=/home/user1/r12/disco; V=/home/user1/approachb_3d_learning
export PY=$V/venv_phys/bin/python TORCH_SP=$V/venv/lib/python3.12/site-packages DISCO_CODE=$W/disco_grid ABF_ROOT=$W/empty_abf_root ABF_CODE=/home/user1/r11/code/approach_b_final
export DISCO_ROOT=$W/disco_root FIN3D_CODE=/home/user1/r11/teacher/code FIN3D_SRC=/home/user1/r11/teacher/src/dataset_bd_classquota_without_home_position_no_overpass
export DISCO_H=12 DISCO_STOP=none DISCO_HFEAT=none MUJOCO_GL=disable CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
