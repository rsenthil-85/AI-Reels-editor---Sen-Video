"""auto_graphics.py - the style's graphics, made from the speaker's own words, with no AI assistant.

When nobody is waiting on the edit page (ChatGPT Codex, OpenCode, a local model, or no AI at all), the automatic edit
used to come out as face + captions only. This builds each style's graphics with fixed rules instead:

  - a graphic in the first second (title / hook band), always
  - stickers on words that have an icon (AI, video, voice, money, time, ...)
  - numbered full-screen points (cartoon, phone mock-up or card, depending on the style)
  - a checklist of the topics the speaker named (if ticked)
  - a closing line from the last sentence (or the "comment X" line)

Every word on screen is a phrase the speaker said (sentence case), never a new slogan. An assistant that is listening
still writes its own graphics; this is the fallback so every style looks like itself everywhere.

    python auto_graphics.py <name>_edit/plan.json        # fill inserts/overlays in place (for testing)
"""
import json, os, re, sys

STOP = set("""a an the and or but so to of in on at for with from by as is are was were be been being am do does did
have has had i me my we our you your he she it its they them their this that these those there here what where when why
how which who whom will would can could should shall may might must just very really also too not no yes okay ok oh um
uh like so well then now going gonna want wanna get got let lets let's that's it's i'm we're you're don't can't
about into over up down out if than because all any some one more most much many such only own same other""".split())
FILLER_START = ("so", "and", "okay", "ok", "hi", "hello", "hey", "guys", "friends", "basically", "actually", "um", "uh",
                "like", "well", "now", "see", "you know")

# word (lower case, no punctuation) -> (lucide icon, label shown under it or None = the word itself)
ICONS = {
    "ai": ("sparkles", "AI"), "chatgpt": ("bot", "ChatGPT"), "claude": ("bot", "Claude"), "gemini": ("sparkles", "Gemini"),
    "robot": ("bot", None), "bot": ("bot", None), "agent": ("bot", None), "agents": ("bot", None),
    "video": ("clapperboard", None), "videos": ("clapperboard", None), "reel": ("clapperboard", None), "reels": ("clapperboard", None),
    "shorts": ("clapperboard", None), "editor": ("scissors", None), "edit": ("scissors", None), "editing": ("scissors", None),
    "voice": ("mic", None), "speech": ("mic", None), "audio": ("mic", None), "podcast": ("mic", None),
    "caption": ("captions", None), "captions": ("captions", None), "subtitles": ("captions", None),
    "language": ("languages", None), "languages": ("languages", None), "tamil": ("languages", None), "hindi": ("languages", None),
    "english": ("languages", None), "translate": ("languages", None),
    "money": ("banknote", None), "income": ("banknote", None), "earn": ("banknote", None), "salary": ("banknote", None),
    "dollars": ("dollar-sign", None), "rupees": ("banknote", None), "profit": ("trending-up", None), "save": ("piggy-bank", None),
    "time": ("clock", None), "hours": ("clock", None), "minutes": ("clock", None), "fast": ("zap", None), "faster": ("zap", None),
    "youtube": ("video", "YouTube"), "channel": ("video", None), "instagram": ("camera", "Instagram"), "camera": ("camera", None),
    "phone": ("smartphone", None), "mobile": ("smartphone", None), "laptop": ("laptop", None), "computer": ("laptop", None),
    "website": ("globe", None), "online": ("globe", None), "internet": ("globe", None), "code": ("code", None), "coding": ("code", None),
    "app": ("smartphone", None), "idea": ("lightbulb", None), "ideas": ("lightbulb", None), "tip": ("lightbulb", None),
    "goal": ("target", None), "growth": ("trending-up", None), "grow": ("trending-up", None), "views": ("trending-up", None),
    "viral": ("trending-up", None), "followers": ("users", None), "people": ("users", None), "audience": ("users", None),
    "comment": ("message-circle", None), "test": ("flask-conical", None), "testing": ("flask-conical", None),
    "style": ("palette", None), "design": ("palette", None), "template": ("palette", None), "music": ("music", None),
    "photo": ("image", None), "image": ("image", None), "images": ("image", None), "email": ("mail", None),
    "learn": ("graduation-cap", None), "course": ("graduation-cap", None), "business": ("briefcase", None), "job": ("briefcase", None),
    "future": ("rocket", None), "launch": ("rocket", None), "build": ("rocket", None), "building": ("rocket", None),
    "automatic": ("wand", None), "automate": ("wand", None), "magic": ("wand", None), "free": ("star", None),
    "tool": ("wand", None), "tools": ("wand", None), "prompt": ("pen-tool", None), "write": ("pen-tool", None),
}
STICKER_COLORS = ["#2F6FED", "#E8603C", "#16A34A", "#8B5CF6"]
CTA = ("comment", "follow", "subscribe", "link", "dm", "share", "save this")
PROBLEM = ("hours", "hard", "problem", "struggle", "waste", "wasted", "tired", "difficult", "manually", "used to", "boring", "slow", "stuck")
FIX = ("ai", "automatic", "automatically", "built", "build", "solve", "easy", "tool", "robot", "agent", "editor", "now")
HOW = ("how", "works", "working", "process", "step", "steps", "first", "then", "test", "testing")
COMPARE = ("before", "after", "instead", "versus", "vs", "better", "compare", "than")

def clean(w): return re.sub(r"[^\w'$%₹.-]", "", w.lower()).strip(".")

def sentences(words):
    """Speaker's sentences: break at . ? ! or a pause over 0.7 s or after 7 s."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w); nxt = words[i + 1] if i + 1 < len(words) else None
        if not nxt or re.search(r"[.!?]$", w["w"]) or nxt["s"] - w["e"] > 0.7 or w["e"] - cur[0]["s"] > 7:
            out.append({"t0": cur[0]["s"], "t1": cur[-1]["e"], "words": cur, "text": " ".join(x["w"] for x in cur)})
            cur = []
    return out

def tidy(text, n=6):
    """Sentence case, no trailing full stop, at most n words, filler openers dropped."""
    ws = text.split()
    while ws and clean(ws[0]) in FILLER_START and len(ws) > 2: ws = ws[1:]
    ws = ws[:n]
    s = " ".join(ws).strip(" ,;:-")
    s = re.sub(r"[.,;:!]+$", "", s)
    if not s: return ""
    out = []
    for i, w in enumerate(s.split()):   # keep acronyms (AI, YouTube); lower-case Whisper's Title Case Words
        keep = w.isupper() and len(w) > 1 or w == "I" or any(c.isupper() for c in w[1:])
        out.append(w if keep else (w[:1].upper() + w[1:].lower() if i == 0 else w.lower()))
    return " ".join(out)

def key_terms(sent):
    """Content words of a sentence, in order (no stop words)."""
    return [re.sub(r"[^\w'$%₹-]", "", w["w"]) for w in sent["words"] if clean(w["w"]) not in STOP and len(clean(w["w"])) > 1]

def key_phrase(sent, n=3):
    k = key_terms(sent)
    return tidy(" ".join(k[:n]), n) if k else tidy(sent["text"], n)

def has(sent, words):
    t = " " + " ".join(clean(w["w"]) for w in sent["words"]) + " "
    return any(" " + x + " " in t for x in words)

def number_in(sent):
    for w in sent["words"]:
        m = re.search(r"[$₹]?\d[\d,.]*\s*%?[kKmM]?", w["w"])
        if m and len(m.group().strip()) > 0: return m.group().strip()
    return None

def build(plan, words, style, extras, dur):
    extras = set(extras or [])
    S = [s for s in sentences(words) if s["words"]]
    if not S: return [], [], []
    layout = plan.get("layout") or {"animated": "studio", "simple": "face"}.get(style, style)
    toon = style == "animated" or "toon" in extras
    inserts, overlays, said = [], [], []
    busy = []   # time windows covered by full-screen graphics (no stickers there)

    # ---- 1. a graphic in the first second: title from the opening line(s)
    s0 = S[0]; title = tidy(s0["text"], 6)
    i1 = 1
    if len(title.split()) < 3 and len(S) > 1: title = tidy(s0["text"] + " " + S[1]["text"], 6); i1 = 2
    sub = tidy(S[i1]["text"], 6) if len(S) > i1 else ""
    hook_end = round(min(max(2.6, S[i1 - 1]["t1"] + 0.2), 4.0, dur * 0.3), 2)
    if layout == "studio":
        top = ({"type": "toon", "scene": scene_for(s0, 0), "l1": key_phrase(s0, 2)} if toon else
               phone(s0, S))
        inserts.append({"t0": 0.0, "t1": hook_end, "mode": "top", "gfx": top})
        overlays.append({"t": 0.0, "dur": hook_end, "gfx": {"type": "band", "l1": fit(title, 30), "l2": fit(sub, 34), "y": 0.38}})
    elif layout == "mixed":
        inserts.append({"t0": 0.0, "t1": hook_end, "mode": "top", "gfx": {"type": "title", "l1": title, "l2": sub}})
    elif layout == "news":
        overlays.append({"t": 0.0, "dur": hook_end, "gfx": {"type": "badge", "text": "New", "tone": "red"}})
        overlays.append({"t": 0.0, "dur": hook_end, "gfx": {"type": "band", "l1": fit(title, 30), "l2": fit(sub, 34), "y": 0.62}})
    else:   # face / tutorial: a title card over the face
        overlays.append({"t": 0.0, "dur": hook_end, "gfx": {"type": "chapter", "label": sub, "word": title, "center": 1, "keepcase": 1}})
    said.append(f"opening title \"{title}\"")
    busy.append((0.0, hook_end))

    # ---- 2. the closing line: the "comment X" line, else the last sentence
    cta = next((s for s in reversed(S) if has(s, CTA)), None)
    last = cta or S[-1]
    end_t0 = None
    if last["t0"] > hook_end + 2 and layout in ("studio", "mixed"):
        ws = [re.sub(r"[.,!?]+$", "", w["w"]) for w in last["words"]]
        if cta and any(clean(w) == "comment" for w in ws):
            i = [clean(w) for w in ws].index("comment"); word = tidy(" ".join(ws[i + 1:i + 3]), 2) or "Comment"; l1 = "Comment"
        else:
            word = tidy(" ".join(ws[-2:]), 2); l1 = tidy(" ".join(ws[:-2]), 6)
        end_t0 = last["t0"]
        if layout == "studio":
            overlays.append({"t": round(last["t0"], 2), "dur": round(max(2.0, min(3.5, dur - last["t0"])), 2),
                             "gfx": {"type": "ctaword", "word": word, "l1": l1, "y": 0.3, "size": 0.062,
                                     "c1": "#F4FFB0", "c2": "#D7FF3A", "glow": "rgba(215,255,58,.6)"}})
        else:
            overlays.append({"t": round(last["t0"], 2), "dur": round(max(2.0, min(3.5, dur - last["t0"])), 2),
                             "gfx": {"type": "comment", "l1": l1 or "Comment", "word": word}} if cta else
                            {"t": round(last["t0"], 2), "dur": round(max(2.0, min(3.0, dur - last["t0"])), 2),
                             "gfx": {"type": "chapter", "label": l1, "word": word, "center": 1, "keepcase": 1}})
        said.append(f"closing line \"{word}\"")

    # ---- 3. the points: full-screen graphics on the strongest sentences, 4 s or more apart
    limit = end_t0 if end_t0 else dur
    cands = [s for s in S[i1:] if s["t0"] > hook_end + 1.5 and s["t0"] + 2.5 < limit - 0.5 and len(key_terms(s)) >= 1]
    score = lambda s: (2 if number_in(s) else 0) + sum(1 for w in s["words"] if clean(w["w"]) in ICONS) + min(len(key_terms(s)), 4) * 0.3
    want = max(1, min(4, int(dur // 9))) if layout != "face" else max(1, min(2, int(dur // 15)))
    picked = []
    for s in sorted(cands, key=score, reverse=True):
        if len(picked) >= want: break
        if all(abs(s["t0"] - p["t0"]) > 5.0 for p in picked): picked.append(s)
    picked.sort(key=lambda s: s["t0"])
    topics = []   # things the speaker named that have an icon ("reels editor" = one topic), for the checklist
    for s in S:
        run = []
        for w in s["words"] + [{"w": "."}]:
            c = clean(w["w"])
            if c in ICONS: run.append(w); continue
            if run:
                ic = ICONS[clean(run[-1]["w"])]
                lbl = ic[1] if len(run) == 1 and ic[1] else tidy(" ".join(re.sub(r"[^\w'-]", "", x["w"]) for x in run), 3)
                if ic[0] not in [t[1] for t in topics] and lbl.lower() not in [t[0].lower() for t in topics]: topics.append((lbl, ic[0]))
                run = []
    check_at = None
    if "checklist" in extras and len(topics) >= 2 and picked:
        check_at = picked[len(picked) // 2]["t0"] if len(picked) > 1 else picked[0]["t0"]
    n = 0
    for k, s in enumerate(picked):
        t0 = round(s["t0"], 2); t1 = round(min(t0 + max(2.5, min(4.0, s["t1"] - s["t0"] + 0.4)), limit - 0.3), 2)
        if t1 - t0 < 2.0: continue
        n += 1; num = number_in(s)
        if s["t0"] == check_at:
            items = "|".join(t[0] for t in topics[:4]); icons = "|".join(t[1] for t in topics[:4])
            g = ({"type": "toon", "scene": "checklist", "items": items} if toon else
                 {"type": "checklist", "items": items, "icons": icons})
            said.append("checklist " + items.replace("|", ", "))
        elif layout == "studio":
            g = ({"type": "toon", "scene": scene_for(s, k), "l1": key_phrase(s, 2)} if toon else
                 phone(s, S, num))
        elif num and layout in ("mixed", "face", "news", "tutorial"):
            g = {"type": "counter", "value": num, "caption": tidy(s["text"], 6)}
        else:
            terms = [t for t in topics if any(clean(w["w"]) in ICONS and ICONS[clean(w["w"])][0] == t[1] for w in s["words"])]
            if layout == "mixed" and len(terms) >= 2:
                g = {"type": "diagram", "head": tidy(s["text"], 6), "items": "|".join(t[0] for t in terms[:3]), "icons": "|".join(t[1] for t in terms[:3])}
            else:
                g = {"type": "chapter", "label": tidy(s["text"], 6), "word": key_phrase(s, 2), "center": 1, "keepcase": 1}
        if layout == "studio" and g["type"] == "checklist" and not toon:
            inserts.append({"t0": t0, "t1": t1, "mode": "top", "gfx": g}); busy.append((t0, t1))
            overlays.append({"t": t0, "dur": round(t1 - t0, 2), "gfx": {"type": "bignum", "n": str(n), "y": 0.62, "size": 0.16}})
        elif layout == "studio" or g["type"] in ("checklist", "toon", "device"):
            inserts.append({"t0": t0, "t1": t1, "mode": "full", "gfx": g}); busy.append((t0, t1))
            if layout == "studio": overlays.append({"t": t0, "dur": round(t1 - t0, 2), "gfx": {"type": "bignum", "n": str(n), "y": 0.82}})
        elif layout == "mixed":
            inserts.append({"t0": t0, "t1": t1, "mode": "top", "gfx": g}); busy.append((t0, t1))
        else:
            overlays.append({"t": t0, "dur": round(t1 - t0, 2), "gfx": g}); busy.append((t0, t1))
    if n: said.append(f"{n} point graphic{'s' if n > 1 else ''}")

    # ---- 4. stickers on words with an icon, away from the full-screen graphics
    if "stickers" in extras or layout == "mixed":
        used, last_t, side = set(), -9.0, 0
        free = lambda a, b: all(b < x0 - 0.2 or a > x1 + 0.2 for x0, x1 in busy) and (not end_t0 or b < end_t0)
        for w in words:
            c = clean(w["w"])
            if c not in ICONS or ICONS[c][0] in used: continue
            t = round(w["s"], 2)
            if t - last_t < 2.5 or not free(t, t + 1.5): continue
            ic, lbl = ICONS[c]
            overlays.append({"t": t, "dur": 1.5, "gfx": {"type": "sticker", "icon": ic, "label": lbl or tidy(re.sub(r"[^\w'-]", "", w["w"]), 1),
                                                        "color": STICKER_COLORS[len(used) % 4]}, "x": 0.22 if side % 2 == 0 else 0.78, "y": 0.62})
            used.add(ic); last_t = t; side += 1
            if len(used) >= max(2, int(dur // 5)): break
        if used: said.append(f"{len(used)} sticker{'s' if len(used) > 1 else ''}")
    overlays.sort(key=lambda o: o["t"])
    return inserts, overlays, said

def fit(text, n):
    """Cut a line at a word boundary to at most n characters (the band is one line)."""
    if len(text) <= n: return text
    out = ""
    for w in text.split():
        if len((out + " " + w).strip()) > n: break
        out = (out + " " + w).strip()
    return re.sub(r"[,;:]$", "", out or text[:n])

def phone(s, S, num=None):
    """Phone mock-up standing in for B-roll: the point as the screen's title, the speaker's line, the topics it names."""
    rows = []
    for w in s["words"]:
        c = clean(w["w"])
        if c in ICONS:
            lbl = ICONS[c][1] or tidy(re.sub(r"[^\w'-]", "", w["w"]), 1)
            if lbl not in [r.split(":")[0] for r in rows]: rows.append(lbl + ":✓")
    return {"type": "device", "kind": "phone", "head": key_phrase(s, 3), "sub": "", "label": fit(tidy(s["text"], 8), 30),
            "value": num or fit(key_phrase(s, 2), 14), "rows": "|".join(rows[:3]), "pct": 72}

def scene_for(s, k):
    if has(s, PROBLEM): return "struggle"
    if has(s, COMPARE): return "beforeafter"
    if has(s, HOW): return "machine"
    if has(s, FIX): return "relief"
    return ["machine", "relief", "beforeafter"][k % 3]

if __name__ == "__main__":
    pp = sys.argv[1]; P = json.load(open(pp, encoding="utf-8")); base = os.path.dirname(pp)
    W = json.load(open(os.path.join(base, P["words"]), encoding="utf-8"))
    ans = P.get("_answers", {})
    ins, ovs, said = build(P, W, P.get("_style", "mixed"), sys.argv[2].split(",") if len(sys.argv) > 2 else ans.get("extras", []), W[-1]["e"])
    P["inserts"], P["overlays"] = ins, ovs
    json.dump(P, open(pp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("added:", "; ".join(said))
