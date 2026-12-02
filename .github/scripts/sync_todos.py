#!/usr/bin/env python3
import re, subprocess, sys, difflib

MAIN_SHA = "266cbc22215201a93c02e37200fe32be98a9e931"
README = "README.md"

CONFIG = {
 "luffy/deepscaler/utils.py": {
   "old":[45,46,47,48,49,50,51,52,88,89,90,91,92,93,94,95],
   "new_expected":[45,46,47,107,108,109,110,111,112,113,114],
   "removed":{45,46,47,48,49},
   "mapping":{50:45,51:46,52:47,88:107,89:108,90:109,91:110,92:111,93:112,94:113,95:114}},
 "luffy/verl/verl/protocol.py": {
   "old":[114,115,116,117,118,131,132,133,134,135,156,252,338],
   "new_expected":[114,115,136,137,169,265,351],
   "removed":{114,115,116,131,132,134},
   "mapping":{117:114,118:115,133:136,135:137,156:169,252:265,338:351}},
}

ENTRY_RE = re.compile(r'^- \[ \] \*\*(?P<path>.+?):(?P<ln>\d+)\*\* - ')
TITLE_MARK = "Complete TODO List"

def sh(args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode != 0:
        print("CMD FAILED:", " ".join(args)); print(r.stdout); print(r.stderr)
        sys.exit(2)
    return r.stdout

def code_todo_lines(text):
    return [i for i, line in enumerate(text.splitlines(), 1) if "TODO" in line]

def parse_readme_targets(text):
    res = {p: [] for p in CONFIG}
    all_entries = []
    for line in text.splitlines():
        m = ENTRY_RE.match(line)
        if m:
            p, ln = m.group("path"), int(m.group("ln"))
            all_entries.append((p, ln))
            if p in res:
                res[p].append(ln)
    return res, all_entries

def main():
    chk = subprocess.run(["git","cat-file","-e", MAIN_SHA+"^{commit}"], capture_output=True, text=True)
    if chk.returncode != 0:
        print("main commit missing, attempting fetch")
        sh(["git","fetch","--no-tags","origin",MAIN_SHA])

    for p, cfg in CONFIG.items():
        old_code = sh(["git","show", MAIN_SHA + ":" + p])
        old_nums = code_todo_lines(old_code)
        new_nums = code_todo_lines(open(p, encoding="utf-8").read())
        print("[code] " + p + " old=" + str(old_nums))
        print("[code] " + p + " new=" + str(new_nums))
        assert old_nums == cfg["old"], (p, "old", old_nums, cfg["old"])
        assert new_nums == cfg["new_expected"], (p, "new", new_nums, cfg["new_expected"])

    with open(README, encoding="utf-8") as f:
        original = f.read()

    title_lines = [ln for ln in original.splitlines()
                   if ln.startswith("### ") and TITLE_MARK in ln]
    assert len(title_lines) == 1, ("title", title_lines)

    cur_targets, all_before = parse_readme_targets(original)
    print("README total entries before:", len(all_before))
    print("targets before:", cur_targets)

    if all(cur_targets[p] == CONFIG[p]["new_expected"] for p in CONFIG):
        print("README already synced; no changes.")
        return

    out = []
    deleted = modified = 0
    seen = {p: [] for p in CONFIG}
    for line in original.splitlines(keepends=True):
        body = line[:-1] if line.endswith("\n") else line
        m = ENTRY_RE.match(body)
        if m and m.group("path") in CONFIG:
            p = m.group("path"); ln = int(m.group("ln")); cfg = CONFIG[p]
            assert ln in cfg["old"], "unexpected README line %s:%s" % (p, ln)
            if ln in cfg["removed"]:
                deleted += 1
                continue
            if ln in cfg["mapping"]:
                newln = cfg["mapping"][ln]
                new_body, n = re.subn(r'(:)' + str(ln) + r'(\*\*)',
                                     lambda mm: mm.group(1) + str(newln) + mm.group(2),
                                     body, count=1)
                assert n == 1
                eol = "\n" if line.endswith("\n") else ""
                out.append(new_body + eol)
                modified += 1
                seen[p].append(newln)
                continue
            raise AssertionError("%s:%s neither removed nor mapped" % (p, ln))
        out.append(line)

    assert deleted == 11, deleted
    assert modified == 18, modified
    new_text = "".join(out)

    targets_after, all_after = parse_readme_targets(new_text)
    print("targets after:", targets_after)
    print("README total entries after:", len(all_after))
    assert len(all_after) == len(all_before) - 11
    for p, cfg in CONFIG.items():
        assert seen[p] == cfg["new_expected"], (p, seen[p])
        assert targets_after[p] == cfg["new_expected"], (p, targets_after[p])
    titles2 = [ln for ln in new_text.splitlines()
               if ln.startswith("### ") and TITLE_MARK in ln]
    assert len(titles2) == 1 and titles2[0] == title_lines[0]

    keys = [(p, n) for p, n in all_after]
    bad = [(keys[i], keys[i+1]) for i in range(len(keys)-1) if keys[i] > keys[i+1]]
    print("global ordering inversions:", len(bad))
    if bad:
        print("first inversions:", bad[:5])

    with open(README, "w", encoding="utf-8") as f:
        f.write(new_text)

    diff = difflib.unified_diff(original.splitlines(), new_text.splitlines(),
                               fromfile="README_before", tofile="README_after", lineterm="")
    print("\n===== README DIFF =====")
    for dline in diff:
        print(dline)
    print("===== END DIFF =====\n")
    for p in CONFIG:
        print("--- " + p + " final block ---")
        for ln in new_text.splitlines():
            mm = ENTRY_RE.match(ln)
            if mm and mm.group("path") == p:
                print(ln)
    print("SYNC_OK deleted=%d modified=%d entries %d->%d" %
          (deleted, modified, len(all_before), len(all_after)))

if __name__ == "__main__":
    main()
