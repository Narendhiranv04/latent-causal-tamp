import json
W = "/home/projects/long-horizon/naren_workspace"
ids = [json.loads(l)["root_id"] for l in open(f"{W}/r12/ie/analytical/public_bs395.jsonl")]
P = {json.loads(l)["root_id"]: json.loads(l)["path"] for l in open(f"{W}/r10/k3eval/runs/public/private_r10u_3d.jsonl")}
out = {r: {"path": P[r], "goal": json.load(open(P[r]))["goal"]} for r in ids}
json.dump(out, open(f"{W}/r12/ie/PRIVATE_bs395_g2paths.json", "w")); print(len(out), list(out.values())[0]["goal"])
