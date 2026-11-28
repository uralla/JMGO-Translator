"""Local dictionary: curated public entries override an optional private dictionary."""
import json, re, unicodedata
from pathlib import Path
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parent

def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()

def load(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["entries"], data["aliases"]

PUBLIC, ALIASES = load(ROOT / "dictionary.json")
try:
    LOCAL, LOCAL_ALIASES = load(ROOT / "dictionary.local.json")
except FileNotFoundError:
    LOCAL, LOCAL_ALIASES = {}, {}
DB = {**LOCAL}
for key, value in PUBLIC.items():
    DB[key] = {**DB.get(key, {}), **value}
ALL_ALIASES = {**LOCAL_ALIASES, **ALIASES}

def ui_translate(text, lang):
    return translate(text, lang, fuzzy=False)

def translate(text, lang="ru", fuzzy=True):
    if lang == "original":
        return text, "original"
    key = normalize(text)
    canonical = ALL_ALIASES.get(key, key)
    value = DB.get(canonical, {}).get(lang)
    if value:
        return value, "alias" if canonical != key else "exact"
    if fuzzy and len(key) >= 5 and re.search(r"[\u3400-\u9fff]", key):
        candidates = sorted(((SequenceMatcher(None, key, k).ratio(), k)
            for k, v in DB.items() if lang in v and abs(len(k)-len(key)) <= 1), reverse=True)
        if candidates and candidates[0][0] >= .83 and (len(candidates)==1 or candidates[0][0]-candidates[1][0]>=.12):
            return DB[candidates[0][1]][lang], "fuzzy"
    return None, "unknown"

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["ru","en","original"], default="ru")
    parser.add_argument("--ocr", help="TSV output from ocr.swift")
    parser.add_argument("text", nargs="*")
    args = parser.parse_args()
    if args.ocr:
        for line in Path(args.ocr).read_text(encoding="utf-8").splitlines():
            fields = line.split("\t", 4)
            if len(fields)!=5: continue
            value, method=translate(fields[4],args.lang)
            print("\t".join(fields+[value or fields[4],method]))
    else:
        for text in args.text:
            print(text, *translate(text,args.lang), sep="\t")
