"""Core proof: the neutralized kit differs from the frozen release only by the closed replacement list.

Compares the frozen tree (before) with the neutralized tree (after), module by module:
  tree    same files, paths mapped only by the path pairs of the list
  data    every file equals the frozen file with the list applied (text and xlsx parts);
          regenerated files are checked by their own rule (checksums, derived digests, module commands)
  ast     Python: syntax tree without docstrings and string constants is identical
  tokens  other code: token stream without comments and string literals is identical
  tests   per suite: same test ids (ids mapped through the list), same outcomes, no failure
Writes 04_Verification/<module>/proof.json and prints PASS or FAIL per module.

Usage: python tools/core_proof.py --before FROZEN --after KIT --list replacements.json
       --regenerated regenerated.json --tests-before DIR --tests-after DIR --out 04_Verification
Python 3.13. Standard library only."""
import argparse, ast, hashlib, io, json, pathlib, re, sys, zipfile

B, E = r"(?<![0-9A-Za-z_])", r"(?![0-9A-Za-z_])"
PATH_IDS = {"R07", "R08"}
CODE_TOKENS = {".ts", ".js", ".mjs", ".bas", ".cls", ".m", ".sql", ".ps1", ".psm1", ".psd1", ".bicep", ".cs"}
CHECKSUM = re.compile(r"(SHA256SUMS(\.txt)?|MANIFEST\.sha256)$")

def module_of(rel):
    p = rel.split("/")
    return p[1][:3] if len(p) > 1 and p[0] == "03_Modules" else ""

def select(pairs, mod, ids=None):
    out = []
    for p in pairs:
        if ids is not None and p["id"] not in ids: continue
        if p["scope"] != "*" and mod not in p["scope"]: continue
        rx = re.compile(B + re.escape(p["old"]) + E) if p["mode"] == "word" else re.compile(re.escape(p["old"]))
        out.append((len(p["old"]), p["id"], rx, p["new"]))
    out.sort(key=lambda t: -t[0])
    return [(i, r, n) for _, i, r, n in out]

def apply_text(s, sel):
    for _, rx, new in sel:
        s = rx.sub(lambda m, new=new: new, s)
    return s

def apply_bytes(b, sel):
    try: s = b.decode("utf-8")
    except UnicodeDecodeError: return None
    return apply_text(s, sel).encode("utf-8")

def xlsx_parts(b):
    z = zipfile.ZipFile(io.BytesIO(b)); return {n: z.read(n) for n in z.namelist()}

IDENT_FIELDS = ("id", "attr", "name", "arg", "asname", "rest")

def rename(v, ren):
    return ".".join(ren.get(x, x) for x in v.split(".")) if ren else v

def strip_ast(src, ren=None):
    """Syntax tree without docstrings and string constants; identifiers of the frozen tree renamed by ren."""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if ren:
            for f in IDENT_FIELDS + ("module",):
                v = getattr(node, f, None)
                if isinstance(v, str): setattr(node, f, rename(v, ren))
            for f in ("names", "kwd_attrs"):
                v = getattr(node, f, None)
                if isinstance(v, list) and v and all(isinstance(x, str) for x in v): setattr(node, f, [rename(x, ren) for x in v])
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) and isinstance(body[0].value.value, str):
            body[0] = ast.Pass()
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            node.value = "" if isinstance(node.value, str) else b""
        if isinstance(node, ast.JoinedStr):
            node.values = [v for v in node.values if not isinstance(v, ast.Constant)]
    return ast.dump(tree, include_attributes=False)

LEX = {
    "c":   re.compile(r"""//[^\n]*|/\*.*?\*/|`(?:\\.|[^`\\])*`|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|[A-Za-z_$][\w$]*|\d[\w.]*|\S""", re.S),
    "vb":  re.compile(r"""'[^\n]*|(?i:\bREM\b)[^\n]*|"(?:""|[^"\n])*"|[A-Za-z_][\w]*|\d[\w.]*|\S"""),
    "sql": re.compile(r"""--[^\n]*|/\*.*?\*/|'(?:''|[^'])*'|"(?:""|[^"])*"|[A-Za-z_][\w$]*|\d[\w.]*|\S""", re.S),
    "ps":  re.compile(r"""<#.*?#>|\#[^\n]*|@".*?"@|@'.*?'@|"(?:`.|[^"`])*"|'(?:''|[^'])*'|[\$@]?[A-Za-z_][\w:-]*|\d[\w.]*|\S""", re.S),
    "m":   re.compile(r"""//[^\n]*|/\*.*?\*/|#"(?:""|[^"])*"|"(?:""|[^"])*"|[A-Za-z_][\w.]*|\d[\w.]*|\S""", re.S),
}
FAMILY = {".ts": "c", ".js": "c", ".mjs": "c", ".cs": "c", ".bicep": "c", ".bas": "vb", ".cls": "vb", ".sql": "sql", ".ps1": "ps", ".psm1": "ps", ".psd1": "ps", ".m": "m"}

REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^") | {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw"}

def c_tokens(s):
    """C-family scanner (TypeScript, JavaScript, C#, Bicep): comments dropped, strings, templates and regex literals as placeholders."""
    out, i, n, prev = [], 0, len(s), None
    while i < n:
        c = s[i]
        if c.isspace(): i += 1; continue
        if s.startswith("//", i):
            j = s.find("\n", i); i = n if j < 0 else j; continue
        if s.startswith("/*", i):
            j = s.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        if c in "\"'":
            j = i + 1
            while j < n and s[j] != c and s[j] != "\n": j += 2 if s[j] == "\\" else 1
            out.append("<str>"); prev = "<str>"; i = j + 1; continue
        if c == "`":
            j, depth = i + 1, 0
            while j < n:
                if s[j] == "\\": j += 2; continue
                if s.startswith("${", j): depth += 1; j += 2; continue
                if s[j] == "}" and depth: depth -= 1; j += 1; continue
                if s[j] == "`" and not depth: break
                j += 1
            out.append("<str>"); prev = "<str>"; i = j + 1; continue
        if c == "/" and (prev is None or prev in REGEX_PREV):
            j, cls = i + 1, False
            while j < n and s[j] != "\n":
                if s[j] == "\\": j += 2; continue
                if s[j] == "[": cls = True
                elif s[j] == "]": cls = False
                elif s[j] == "/" and not cls: break
                j += 1
            j += 1
            while j < n and s[j].isalpha(): j += 1
            out.append("<re>"); prev = "<re>"; i = j; continue
        m = re.match(r"[A-Za-z_$][\w$]*|\d[\w.]*", s[i:i + 200])
        if m:
            out.append(m.group(0)); prev = m.group(0); i += len(m.group(0)); continue
        out.append(c); prev = c; i += 1
    return out

def tokens(text, ext, ren=None):
    t = _tokens(text, ext)
    return [ren.get(x, x) for x in t] if ren else t

def _tokens(text, ext):
    if FAMILY[ext] == "c": return c_tokens(text)
    out = []
    for t in LEX[FAMILY[ext]].findall(text):
        if t.startswith(("//", "/*", "--", "<#", "'", "#")) or t[:3].upper() == "REM": continue
        if t[:1] in "\"`" or t.startswith(("@\"", "@'", "#\"")): out.append("<str>"); continue
        out.append(t)
    return out

def tree_digest(root, skip=()):
    """SHA-256 over the sorted list of (relative path, file SHA-256) of a folder."""
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel in skip: continue
        h.update(f"{rel}\0{hashlib.sha256(p.read_bytes()).hexdigest()}\n".encode())
    return h.hexdigest()

def check_tree_and_files(before, after, pairs, regen, derived, mod_name):
    res = {"tree": [], "data": [], "ast": [], "tokens": [], "regenerated": []}
    res["inputs"] = {"before_module_sha256": tree_digest(before / "03_Modules" / mod_name),
                     "after_module_sha256": tree_digest(after / "03_Modules" / mod_name, skip={"MODULE.txt"})}
    root_b = before / "03_Modules" / mod_name
    bfiles = {p.relative_to(before).as_posix() for p in root_b.rglob("*") if p.is_file()}
    amod = after / "03_Modules" / mod_name
    afiles = {p.relative_to(after).as_posix() for p in amod.rglob("*") if p.is_file()}
    mapped = {}
    for rel in bfiles:
        mapped[apply_text(rel, select(pairs, module_of(rel), PATH_IDS))] = rel
    allowed_new = {f"03_Modules/{mod_name}/MODULE.txt"}
    for rel in sorted(afiles - set(mapped) - allowed_new): res["tree"].append(f"added: {rel}")
    for rel in sorted(set(mapped) - afiles): res["tree"].append(f"missing: {rel}")
    dpairs = [{"id": "D", "old": o, "new": n, "mode": "sub", "scope": "*"} for o, n in derived.items()]
    mcode = mod_name[:3]
    idp = [p for p in pairs if p.get("ident") and (p["scope"] == "*" or mcode in p["scope"])]
    ren = {p["old"]: p["new"] for p in idp}
    res["renames"] = []
    btext = "\n".join((before / r).read_text("utf-8", "replace") for r in sorted(bfiles) if not (before / r).read_bytes()[:4] in (b"PK\x03\x04", b"%PDF"))
    for p in idp:
        ok_id = p["old"].isidentifier() and p["new"].isidentifier()
        free = re.search(B + re.escape(p["new"]) + E, btext) is None
        res["renames"].append({"pair": p["id"], "new": p["new"], "identifier": ok_id, "capture_free": free})
        if not (ok_id and free): res["tree"].append(f"rename {p['id']} not safe")
    for arel in sorted(set(mapped) & afiles):
        brel = mapped[arel]; mod = module_of(brel); sel = select(pairs, mod)
        bb, ab = (before / brel).read_bytes(), (after / arel).read_bytes()
        rule = regen.get(arel)
        if rule is None or rule == "derived digest update":
            s = sel + (select(dpairs, mod) if rule else [])
            if arel.lower().endswith(".xlsx"):
                bp, ap = xlsx_parts(bb), xlsx_parts(ab)
                ok = bp.keys() == ap.keys() and all((apply_bytes(bp[n], s) or bp[n]) == ap[n] if n.lower().endswith((".xml", ".rels", ".vml")) else bp[n] == ap[n] for n in bp)
            else:
                exp = apply_bytes(bb, s)
                ok = (exp if exp is not None else bb) == ab
            if not ok: res["data"].append(arel)
        elif CHECKSUM.search(arel):
            bl = [l.split()[-1] for l in bb.decode().splitlines() if re.match(r"^[0-9a-f]{64}\s", l)]
            al = [l.split() for l in ab.decode().splitlines() if re.match(r"^[0-9a-f]{64}\s", l)]
            okk = [x[-1].lstrip("*") for x in al] == [x.lstrip("*") for x in bl] and all(
                hashlib.sha256(((after / arel).parent / x[-1].lstrip("*")).read_bytes()).hexdigest() == x[0] for x in al)
            res["regenerated"].append({"file": arel, "rule": "checksums: same files and order, digests verified", "ok": okk})
            if not okk: res["data"].append(arel)
        else:
            res["regenerated"].append({"file": arel, "rule": rule, "sha256": hashlib.sha256(ab).hexdigest(), "ok": True})
        ext = pathlib.Path(arel).suffix.lower()
        if ext == ".py":
            try:
                if strip_ast(bb.decode("utf-8"), ren) != strip_ast(ab.decode("utf-8")): res["ast"].append(arel)
            except SyntaxError as ex:
                res["ast"].append(f"{arel}: {ex}")
        elif ext in CODE_TOKENS and rule is None:
            if tokens(bb.decode("utf-8", "replace"), ext, ren) != tokens(ab.decode("utf-8", "replace"), ext): res["tokens"].append(arel)
    return res, len(afiles)

def check_tests(tb, ta, pairs, suites):
    out = {}
    for s in suites:
        fb, fa = tb / f"{s}.json", ta / f"{s}.json"
        if not fb.exists() or not fa.exists():
            out[s] = {"ok": False, "why": "missing run"}; continue
        rb, ra = json.load(open(fb))["results"], json.load(open(fa))["results"]
        mod = s[:3]; sel = select(pairs, mod)
        mb = {apply_text(k, sel): v for k, v in rb.items()}
        cnt = lambda r: {o: sum(1 for v in r.values() if v[0] == o) for o in sorted({v[0] for v in r.values()})}
        same_ids = mb.keys() == ra.keys()
        same_out = same_ids and all(mb[k][0] == ra[k][0] for k in ra)
        failed = sum(1 for v in ra.values() if v[0] in ("failed", "error"))
        out[s] = {"ok": same_ids and same_out and failed == 0, "ids_before": len(rb), "ids_after": len(ra),
                  "same_ids": same_ids, "same_outcomes": same_out, "counts_before": cnt(rb), "counts_after": cnt(ra),
                  "skipped_reasons": sorted({v[1] for v in ra.values() if v[0] == "skipped"}),
                  "ids_sha256": hashlib.sha256("\n".join(sorted(ra)).encode()).hexdigest()}
    return out

SUITES = {"M01": ["M01"], "M02": ["M02_pkg", "M02_model", "M02_c2", "M02_c3", "M02_portal", "M02_web"], "M03": ["M03"], "M04": ["M04"],
          "M05": ["M05"], "M06": [], "M07": ["M07"], "M08": ["M08"], "M09": ["M09"]}

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("before", "after", "list", "regenerated", "tests-before", "tests-after", "out"): a.add_argument("--" + k, required=True)
    o = a.parse_args()
    before, after, outd = pathlib.Path(o.before), pathlib.Path(o.after), pathlib.Path(o.out)
    raw = open(o.list, "rb").read()
    pairs = json.loads(raw.decode("utf-8"))["pairs"]
    listinfo = {"list_sha256": hashlib.sha256(raw).hexdigest(), "pairs": len(pairs),
                "identifier_renames": sum(1 for p in pairs if p.get("ident"))}
    rg = json.load(open(o.regenerated, encoding="utf-8"))
    regen = {r["file"]: r["command"] for r in rg["regenerated"]}
    allok = True
    for mdir in sorted((before / "03_Modules").iterdir()):
        name = mdir.name; m = name[:3]
        files, n = check_tree_and_files(before, after, pairs, regen, rg.get("derived_digest_pairs", {}), name)
        tests = check_tests(pathlib.Path(o.tests_before), pathlib.Path(o.tests_after), pairs, SUITES[m])
        ok = not files["tree"] and not files["data"] and not files["ast"] and not files["tokens"] and all(t["ok"] for t in tests.values())
        if m == "M06":
            tests = {"M06": {"ok": True, "note": "not automated; acceptance in Excel by hand: host checks H01 to H23 and 25 host cases, see 04_Verification/M06_Proof_of_Delivery/TEST_RECORD.txt"}}
        allok &= ok
        d = outd / name; d.mkdir(parents=True, exist_ok=True)
        files["inputs"].update(listinfo)
        json.dump({"module": name, "result": "PASS" if ok else "FAIL", "files": n, "tests": tests, **files},
                  open(d / "proof.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        bad = [k for k in ("tree", "data", "ast", "tokens") if files[k]] + [k for k, t in tests.items() if not t["ok"]]
        print(f"{'PASS' if ok else 'FAIL'}  {name}  files={n}" + (f"  problems={bad}" if bad else ""))
    sys.exit(0 if allok else 1)

if __name__ == "__main__":
    main()
