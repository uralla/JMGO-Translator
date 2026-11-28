"""Full base dictionary, curated short labels and user overrides."""
import json, re, unicodedata
from threading import RLock
from pathlib import Path
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parent

def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()

def load(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("entries", {})
    aliases = data.get("aliases", {})
    if not isinstance(entries, dict) or not isinstance(aliases, dict):
        raise ValueError(f"Invalid dictionary: {path.name}")
    return {normalize(k): v for k, v in entries.items() if isinstance(v, dict)}, {normalize(k): normalize(v) for k,v in aliases.items() if isinstance(v,str)}

PUBLIC, ALIASES = load(ROOT / "dictionary.json")

def optional(path):
    try:
        return load(path)
    except FileNotFoundError:
        return {}, {}

BASE, BASE_ALIASES = optional(ROOT / "dictionary.base.json")
LOCAL, LOCAL_ALIASES = optional(ROOT / "dictionary.local.json")
DB = {**BASE}
for key, value in LOCAL.items():
    DB[key] = {**DB.get(key, {}), **value}
for key, value in PUBLIC.items():
    DB[key] = {**DB.get(key, {}), **value}
ALL_ALIASES = {**BASE_ALIASES, **LOCAL_ALIASES, **ALIASES}
USER_PATH = ROOT / "dictionary.user.json"
try:
    USER, _ = load(USER_PATH)
except FileNotFoundError:
    USER = {}
USER_LOCK = RLock()

# OCR sometimes includes UI ornaments in the same recognition box.
OCR_EDGE = "｜|♥♡✓✔☑✅ "
CHECK_VALUES = {"低", "中", "高", "关闭", "开启", "开", "关"}

def ocr_text(text):
    return text.strip(OCR_EDGE)

def canonical_key(text):
    key = normalize(text)
    canonical = ALL_ALIASES.get(key, key)
    if canonical in DB or canonical in USER:
        return canonical
    cleaned = normalize(ocr_text(text))
    candidate = ALL_ALIASES.get(cleaned, cleaned)
    if candidate in DB or candidate in USER:
        return candidate
    return canonical

def display_label(text, translation):
    # On JMGO the tick-in-circle is sometimes recognized as a heart.
    # Preserve the selected-value marker when the known value shares its OCR box.
    if translation and text.lstrip().startswith(("♥", "✓", "✔", "☑", "✅")) and canonical_key(text) in CHECK_VALUES:
        return "✓ " + translation
    return translation

def automatic_candidate(text, confidence):
    cleaned = ocr_text(text)
    return len(re.findall(r"[\u3400-\u9fff]", cleaned)) >= 2 and confidence >= .30

def entry_for(text):
    key = normalize(text)
    canonical = canonical_key(text)
    with USER_LOCK:
        return {**DB.get(key, {}), **DB.get(canonical, {}), **USER.get(canonical, {}), **USER.get(key, {})}

def details(text, lang, fallback=None):
    entry = entry_for(text)
    short = entry.get(lang) or fallback or text
    return {
        "short": short,
        "full": entry.get(lang + "_full") or short,
        "help": entry.get(lang + "_help", ""),
        "tip": entry.get(lang + "_tip", ""),
    }

def save_user(text, lang, short, full="", explanation="", tip=""):
    if lang not in ("ru", "en") or not short.strip():
        raise ValueError("A nonempty translation is required")
    key = canonical_key(text)
    with USER_LOCK:
        updated = {**USER, key: {**USER.get(key, {}), lang: short.strip(),
            lang+"_full": full.strip() or short.strip(),
            lang+"_help": explanation.strip(), lang+"_tip": tip.strip()}}
        temp = USER_PATH.with_suffix(".tmp")
        temp.write_text(json.dumps({"entries": updated, "aliases": {}}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        temp.replace(USER_PATH)
        USER.clear()
        USER.update(updated)

def ui_translate(text, lang):
    return translate(text, lang, fuzzy=False)

def translate(text, lang="ru", fuzzy=True):
    if lang == "original":
        return text, "original"
    key = normalize(text)
    canonical = canonical_key(text)
    value = entry_for(text).get(lang)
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
