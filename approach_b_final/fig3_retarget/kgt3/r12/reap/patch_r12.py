#!/usr/bin/env python3
"""Apply the R12 thermal-adaptive / experience-matched patch to REAP's reap/rl/av_star/{worker,training}.py (our copy only).
Every change is gated by R12_* environment variables; with none set the code behaves exactly as the official d2ba23d.
  python3 patch_r12.py AV_STAR_DIR      (expects worker.py.orig / training.py.orig next to the files)
Worker:  R12_CTRL=<dir>: before each episode the worker waits while <dir>/off_<rank> exists (pause only at episode boundaries);
         an episode during which <dir>/freeze_epoch changed (SIGSTOP freeze by the thermal controller: the 60 s search wall limit and
         the checker alarms would be corrupted) is discarded (no sampler update, no training data).
Trainer: R12_ITERS_PER_CHUNK=r: an iteration starts only when total_chunks >= (i+1)/r (blocking get), so iterations <= r x chunks
         (native update-to-data ratio; without it a slower data stream makes the trainer re-sample its buffer up to 10x more);
         R12_MAX_CHUNKS=N: stop after N chunks (native experience total) - save, return;  R12_STAT_S: R12STAT line period;
         R12_RESUME_EVERY=k: atomic resume file (model, both Adam states, counters) every k iterations; R12_RESUME=<file> resumes
         (weights loaded in training.py before workers spawn; optimizers/counters in the trainer);
         R12_CKPT_CHUNKS=m: copy the model to <save_path>/r12_ckpt/c<chunks> every m chunks (experience-indexed learning curve)."""
import sys
from pathlib import Path
D = Path(sys.argv[1])
w = (D / "worker.py.orig").read_text(); t = (D / "training.py.orig").read_text()

def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:80], s.count(a)); return s.replace(a, b)

HELP = '''
# ---- R12 (latent-causal-tamp R12 REAP retraining) helpers; inert unless R12_* env vars are set ----
_R12C = os.environ.get("R12_CTRL")
def _r12_fe():
    if not _R12C: return "0"
    try:
        return open(os.path.join(_R12C, "freeze_epoch")).read().strip()
    except OSError:
        return "0"
def _r12_wait(rank):
    while _R12C and os.path.exists(os.path.join(_R12C, f"off_{rank}")):
        time.sleep(2)
'''
w = rep(w, "\n@dataclass", HELP + "\n@dataclass", 1) if w.count("\n@dataclass") == 1 else w.replace("import numpy as np\n", "import numpy as np\n" + HELP, 1)
w = rep(w, "        while len(batch_states) < 128:\n            se.clean()\n",
        "        while len(batch_states) < 128:\n            _r12_wait(rank)\n            _r12_fe0 = _r12_fe()\n            se.clean()\n")
w = rep(w, "            # get goal length and add meta information\n",
        "            if _r12_fe() != _r12_fe0:\n                print(f\"[worker {rank}] R12 episode discarded (thermal freeze during the episode)\", flush=True)\n                continue\n            # get goal length and add meta information\n")
# trainer
w = rep(w, "    total_backprops = 0\n",
        "    total_backprops = 0\n"
        "    _R12_RATIO = float(os.environ.get(\"R12_ITERS_PER_CHUNK\", \"0\") or 0)\n"
        "    _R12_MAXC = int(os.environ.get(\"R12_MAX_CHUNKS\", \"0\") or 0)\n"
        "    _R12_STAT_S = float(os.environ.get(\"R12_STAT_S\", \"300\"))\n"
        "    _R12_RES_EVERY = int(os.environ.get(\"R12_RESUME_EVERY\", \"0\") or 0)\n"
        "    _R12_CK = int(os.environ.get(\"R12_CKPT_CHUNKS\", \"0\") or 0)\n"
        "    _r12_t_stat = 0.0; _r12_i0 = 0; _r12_next_ck = _R12_CK\n"
        "    if os.environ.get(\"R12_RESUME\"):\n"
        "        _rs = torch.load(os.environ[\"R12_RESUME\"], map_location=device, weights_only=False)\n"
        "        value_optimizer.load_state_dict(_rs[\"value_opt\"]); gnn_optimizer.load_state_dict(_rs[\"gnn_opt\"])\n"
        "        _r12_i0 = int(_rs[\"i\"]) + 1; total_data = int(_rs[\"total_data\"]); total_backprops = int(_rs[\"total_backprops\"])\n"
        "        _r12_next_ck = (total_data // _R12_CK + 1) * _R12_CK if _R12_CK else 0\n"
        "        print(f\"R12 RESUMED i0={_r12_i0} chunks={total_data} updates={total_backprops} from {os.environ['R12_RESUME']}\", flush=True)\n")
w = rep(w, "    for i in range(iter_cap):\n        trainer_iter = i\n",
        "    for i in range(_r12_i0, iter_cap):\n        trainer_iter = i\n"
        "        if _R12C and os.path.exists(os.path.join(_R12C, \"max_chunks\")):\n"
        "            _R12_MAXC = int(open(os.path.join(_R12C, \"max_chunks\")).read().strip() or 0)\n"
        "        if _R12_MAXC and total_data >= _R12_MAXC:\n"
        "            shared_model.save_to_folder(save_path)\n"
        "            torch.save({\"model\": shared_model.state_dict(), \"value_opt\": value_optimizer.state_dict(), \"gnn_opt\": gnn_optimizer.state_dict(),\n"
        "                        \"i\": i - 1, \"total_data\": total_data, \"total_backprops\": total_backprops}, save_path / \"r12_resume_stop.pt\")\n"
        "            print(f\"R12 EXPERIENCE TARGET REACHED chunks={total_data} iters={i} updates={total_backprops}: saving final model, stopping\", flush=True)\n"
        "            break\n"
        "        while _R12C and os.path.exists(os.path.join(_R12C, \"pause_trainer\")):\n"
        "            time.sleep(5)\n"
        "        while _R12_RATIO > 0 and (i + 1) > _R12_RATIO * total_data:\n"
        "            _cb = chunk_queue.get()\n"
        "            buffer.insert(0, torch.load(io.BytesIO(_cb), weights_only=False)); buffer = buffer[:buffer_size]; total_data += 1\n")
w = rep(w, "        if i % 10 == 0:\n            gc.collect()\n            torch.cuda.empty_cache()\n            shared_model.save_to_folder(save_path)\n            print(\"saving model\")",
        "        if i % 10 == 0:\n            gc.collect()\n            torch.cuda.empty_cache()\n            shared_model.save_to_folder(save_path)\n            print(\"saving model\")\n"
        "        if _R12_RES_EVERY and i % _R12_RES_EVERY == 0:\n"
        "            _tmp = save_path / \"r12_resume.pt.tmp\"\n"
        "            torch.save({\"model\": shared_model.state_dict(), \"value_opt\": value_optimizer.state_dict(), \"gnn_opt\": gnn_optimizer.state_dict(),\n"
        "                        \"i\": i, \"total_data\": total_data, \"total_backprops\": total_backprops}, _tmp)\n"
        "            os.replace(_tmp, save_path / \"r12_resume.pt\")\n"
        "        if _R12_CK and total_data >= _r12_next_ck:\n"
        "            shared_model.save_to_folder(save_path / \"r12_ckpt\" / f\"c{_r12_next_ck:05d}\")\n"
        "            _r12_next_ck += _R12_CK\n"
        "        if time.time() - _r12_t_stat >= _R12_STAT_S:\n"
        "            _r12_t_stat = time.time()\n"
        "            print(f\"R12STAT utc={datetime.utcnow().isoformat(timespec='seconds')}Z iter={i} chunks={total_data} updates={total_backprops} \"\n"
        "                  f\"iters_per_chunk={(i + 1) / max(total_data, 1):.4f} updates_per_chunk={total_backprops / max(total_data, 1):.3f} \"\n"
        "                  f\"buffer={len(buffer)} q_loss={stats['q_loss']:.4f} policy_loss={stats['policy_loss']:.4f}\", flush=True)")
# training.py: resume weights before workers spawn
t = rep(t, "    # Move model to GPU and prepare param tensors for cross-process sharing.\n",
        "    if os.environ.get(\"R12_RESUME\"):\n"
        "        import torch as _t2\n"
        "        model.load_state_dict(_t2.load(os.environ[\"R12_RESUME\"], map_location=\"cpu\", weights_only=False)[\"model\"])\n"
        "        print(f\"R12 RESUME: model weights loaded from {os.environ['R12_RESUME']}\", flush=True)\n"
        "    # Move model to GPU and prepare param tensors for cross-process sharing.\n")
(D / "worker.py").write_text(w); (D / "training.py").write_text(t)
print("patched", D)
