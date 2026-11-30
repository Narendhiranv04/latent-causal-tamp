import json,sys
def ld(p): return {(r:=json.loads(l))["root_id"]:(r["decision"],[(m["object_index"],m["destination_cell"]) for m in r["moves"]]) for l in open(p)}
a,b=ld(sys.argv[1]),ld(sys.argv[2]); k=set(a)&set(b)
print(sys.argv[2].split("/")[-1], len(k), "identical", sum(a[x]==b[x] for x in k))
