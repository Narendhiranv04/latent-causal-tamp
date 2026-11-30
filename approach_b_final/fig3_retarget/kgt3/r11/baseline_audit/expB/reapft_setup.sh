L=/home/projects/long-horizon/learned_reap; O=/home/projects/long-horizon/naren_workspace/r11/bl_audit/reap_ft
mkdir -p $O && cd $O
rsync -a --exclude=.venv --exclude=wandb $L/reap/ reap/ && ln -sfn $L/reap/.venv reap/.venv
rsync -a $L/reap_shelf/ reap_shelf/ && rsync -a $L/dataset66/ dataset66/ && rsync -a $L/bd_samples/ bd_samples/ && rsync -a $L/lib66v2/ lib66v2/
mkdir -p models && cp -a $L/models/reap_shelf66_scratch_v4_s1_12h models/
sed -e 's/WANDB_MODE=offline/WANDB_MODE=disabled/' reap_shelf/server/run_train66.sh > run_train66_audit.sh
du -sh $O; df -h $O | tail -1
