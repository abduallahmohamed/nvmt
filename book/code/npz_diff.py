"""Content-level byte-equivalence diff between two npz files (member order +
per-member raw bytes). np.savez stamps each zip member with the wall-clock
time, so the FILE md5 differs run-to-run even when every member is identical;
the members themselves (name order + .npy payload bytes) are the content."""
import sys
import zipfile


def members(path):
    with zipfile.ZipFile(path) as z:
        return z.namelist(), {n: z.read(n) for n in z.namelist()}


def main(a, b):
    names_a, data_a = members(a)
    names_b, data_b = members(b)
    ok = True
    if names_a != names_b:
        ok = False
        only_a = [n for n in names_a if n not in data_b]
        only_b = [n for n in names_b if n not in data_a]
        common_a = [n for n in names_a if n in data_b]
        common_b = [n for n in names_b if n in data_a]
        print(f"MEMBER SET/ORDER DIFF: only-in-A={only_a} only-in-B={only_b}")
        if common_a != common_b:
            print(f"  ORDER DIFF on shared members: A={common_a} B={common_b}")
    for n in names_a:
        if n in data_b and data_a[n] != data_b[n]:
            ok = False
            print(f"  VALUE DIFF: {n} ({len(data_a[n])} vs {len(data_b[n])} bytes)")
    if ok:
        print(f"BYTE-EQUIVALENT: {len(names_a)} members, order + payload bytes identical")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
