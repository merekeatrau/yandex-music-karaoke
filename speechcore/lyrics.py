"""speechcore.lyrics — тайминги строк песни (караоке): текст известен, выравниваем его по отделённому вокалу.

usage: python -m speechcore.lyrics vocals.wav lyrics.txt out.json [--lang uz|ru|kk]

Methods (each gives a start/end per lyric line):
  A  mms_full     torchaudio MMS_FA (multilingual), whole song, star tokens absorb non-lyric singing
  B  mms_chunk    same model, re-aligned only inside gaps between confident "anchor" lines
  C  lang_full    model of the song's language, whole song, emulated star token:
                  uz → facebook/mms-1b-all uzb-script_latin, ru → mms-1b-all rus, kk → K5 (GigaAM CTC)
  D  lang_chunk   the same model inside gaps between anchors
  O  onsets       vocal onsets in the isolated vocal (energy rises after a dip) — used to snap
Voting: the largest group of candidates within AGREE seconds wins (median of the group); a line
without a majority is flagged "check". The result is snapped to a nearby vocal onset.
"""
import sys, json, re, unicodedata, argparse
import numpy as np
import torch, torchaudio
import torchaudio.functional as AF
from .speech import latin, K5, uz_cyr_to_latin, has_uz_cyrillic

AGREE = 0.30      # s, candidates closer than this agree
SNAP = 0.35       # s, snap to a vocal onset within this distance
ANCHOR_OK = 0.15  # s, A and C agree this well + good scores -> anchor
SR = 16000
FRAME = 320 / SR  # wav2vec2 frame = 20 ms


def norm_word(w, alphabet, apos="'"):
    w = w.lower()
    w = re.sub(r"[‘’ʻʼ`´']", apos, w)
    w = unicodedata.normalize("NFKD", w)
    return "".join(c for c in w if c in alphabet)


def load_lines(path):
    return [l.strip() for l in open(path, encoding="utf-8") if l.strip()]


def emissions(model_fn, wave, chunk_s=30):
    out = []
    step = SR * chunk_s
    with torch.inference_mode():
        for i in range(0, wave.shape[1], step):
            out.append(model_fn(wave[:, i:i + step]))
    return torch.cat(out, dim=0)  # (T, V) log-probs


def align(em, words_tok, star_id, blank_id, t0=0.0, frame=FRAME):
    """Forced alignment of a list of words (token-id lists) with star tokens between words-groups.
    words_tok: list of (line_idx, word_idx, [token ids]). Returns {(li,wi): (start,end,score)}."""
    targets, owner = [], []
    prev_line = None
    for li, wi, toks in words_tok:
        if li != prev_line:
            targets.append(star_id); owner.append(None)
            prev_line = li
        for t in toks:
            targets.append(t); owner.append((li, wi))
    targets.append(star_id); owner.append(None)
    tgt = torch.tensor([targets], dtype=torch.int32)
    if em.shape[0] < len(targets):
        return {}
    ali, scores = AF.forced_align(em.unsqueeze(0), tgt, blank=blank_id)
    ali, scores = ali[0], scores[0].exp()
    spans = AF.merge_tokens(ali, scores, blank=blank_id)
    res = {}
    for sp, ow in zip(spans, owner):
        if ow is None:
            continue
        s, e = t0 + sp.start * frame, t0 + sp.end * frame
        if ow in res:
            a, b, sc, n = res[ow]
            res[ow] = (min(a, s), max(b, e), sc + float(sp.score), n + 1)
        else:
            res[ow] = (s, e, float(sp.score), 1)
    return {k: (a, b, sc / n) for k, (a, b, sc, n) in res.items()}


def lines_from_words(words, n_lines, line_words):
    out = []
    for li in range(n_lines):
        ws = [words.get((li, wi)) for wi in range(len(line_words[li]))]
        ws = [w for w in ws if w]
        if not ws:
            out.append(None); continue
        out.append({"start": ws[0][0], "end": ws[-1][1], "score": float(np.mean([w[2] for w in ws])),
                    "first_word_end": ws[0][1], "words": ws})
    return out


class Model:
    def __init__(self, name, model_fn, dictionary, star_id, blank_id, apos="'", frame=FRAME, chunk_s=30, translit=False):
        self.name, self.fn, self.dict, self.star, self.blank = name, model_fn, dictionary, star_id, blank_id
        self.alphabet = set(k for k, v in dictionary.items() if len(k) == 1 and v not in (star_id, blank_id))   # без служебных «-», «*»
        self.apos, self.frame, self.chunk_s, self.translit = apos, frame, chunk_s, translit

    def tokens(self, word):
        w = norm_word(latin(word) if self.translit else word, self.alphabet, self.apos)
        return [self.dict[c] for c in w if c in self.dict]


def mms_fa_model():
    from torchaudio.pipelines import MMS_FA as b
    m = b.get_model(with_star=True).eval()
    d = b.get_dict(star="*")
    fn = lambda x: torch.log_softmax(m(x)[0][0], dim=-1)
    return Model("mms", fn, d, d["*"], 0, translit=True)   # латиница: кириллицу транслитерируем


def mms_lang_model(target="uzb-script_latin", apos="ʻ"):
    from transformers import Wav2Vec2ForCTC, AutoProcessor
    proc = AutoProcessor.from_pretrained("facebook/mms-1b-all", target_lang=target)
    m = Wav2Vec2ForCTC.from_pretrained("facebook/mms-1b-all", target_lang=target, ignore_mismatched_sizes=True).eval()
    vocab = proc.tokenizer.get_vocab()
    blank = vocab.get("<pad>", 0)
    V = m.config.vocab_size
    nonblank = [i for i in range(V) if i != blank]

    def fn(x):
        lp = torch.log_softmax(m(x).logits[0], dim=-1)
        star = lp[:, nonblank].max(dim=1, keepdim=True).values  # wildcard = best non-blank token
        return torch.cat([lp, star], dim=1)

    return Model(target, fn, dict(vocab), V, blank, apos=apos)  # Uzbek latin uses ʻ in oʻ / gʻ


def uzb_model():
    return mms_lang_model("uzb-script_latin", "ʻ")


def k5_model():
    """K5 (казахский + русский, GigaAM CTC, кадр 40 мс, куски ≤ 24 с) с эмулированной звёздочкой."""
    from transformers import AutoModel
    k = AutoModel.from_pretrained(K5, trust_remote_code=True).eval(); inner = k.model
    voc = k.config.cfg["model"]["cfg"]["decoding"]["vocabulary"]
    d = {c: i for i, c in enumerate(voc)}; blank = len(voc); V = blank + 1
    nonblank = [i for i in range(V) if i != blank]

    def fn(x):
        enc, enc_len = inner.forward(x, torch.tensor([x.shape[1]]))
        lp = inner.head(enc)[0, :int(enc_len[0])]
        star = lp[:, nonblank].max(dim=1, keepdim=True).values
        return torch.cat([lp, star], dim=1)

    return Model("k5", fn, d, V, blank, frame=0.04, chunk_s=24)


LANG_MODEL = {"uz": uzb_model, "ru": lambda: mms_lang_model("rus", "'"), "kk": k5_model}


def vocal_onsets(wave):
    a = wave[0].numpy()
    hop = int(SR * 0.02); n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1)); db = 20 * np.log10(rms + 1e-9)
    db = np.convolve(db, np.ones(3) / 3, "same")
    thr = np.percentile(db, 60) - 6
    return [i * 0.02 for i in range(25, n) if db[i] >= thr and db[i - 1] < thr and db[i - 25:i].min() < thr - 8]


def run_model(model, wave, line_words):
    em = emissions(model.fn, wave, model.chunk_s)
    words_tok = [(li, wi, model.tokens(w)) for li, ws in enumerate(line_words) for wi, w in enumerate(ws)]
    words_tok = [x for x in words_tok if x[2]]
    full = lines_from_words(align(em, words_tok, model.star, model.blank, frame=model.frame), len(line_words), line_words)
    return em, words_tok, full


def chunked(model, em, words_tok, line_words, anchors, base):
    """Re-align non-anchor lines only inside the gap between surrounding anchors."""
    n = len(line_words)
    out = list(base)
    i = 0
    T = em.shape[0]
    while i < n:
        if i in anchors:
            i += 1; continue
        j = i
        while j < n and j not in anchors:
            j += 1
        left = anchors.get(i - 1, {"end": 0.0})["end"] - 0.1 if i > 0 else 0.0
        F = model.frame
        right = anchors[j]["start"] + 0.1 if j < n else T * F
        f0, f1 = max(0, int(left / F)), min(T, int(right / F))
        sub = [w for w in words_tok if i <= w[0] < j]
        res = align(em[f0:f1], sub, model.star, model.blank, t0=f0 * F, frame=F)
        part = lines_from_words(res, n, line_words)
        for k in range(i, j):
            out[k] = part[k] if part[k] else base[k]
        i = j
    return out


def db_curve(wave, hop_s=0.02):
    a = wave[0].numpy(); hop = int(SR * hop_s); n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1))
    return np.convolve(20 * np.log10(rms + 1e-9), np.ones(3) / 3, "same")


def breath_rise(db, t0, t1, hop_s=0.02, min_depth=8.0):
    """Deepest short dip (breath) in [t0, t1]; returns the time the voice comes back, or None."""
    i0, i1 = max(15, int(t0 / hop_s)), min(len(db) - 5, int(t1 / hop_s))
    best, best_t = 0.0, None
    for i in range(i0, i1):
        lo = db[i - 15:i].min()                       # quietest point in the 0.3 s before
        depth = min(db[i:i + 5].max(), db[i - 25:i - 15].max() if i >= 25 else db[i]) - lo
        if db[i] - lo >= min_depth and db[i - 1] - lo < min_depth and depth > best:
            best, best_t = depth, i * hop_s
    return best_t


def voice_end(db, t_from, t_max, hop_s=0.02, quiet=0.5):
    """First moment after t_from when the vocal stays quiet for `quiet` seconds (end of singing)."""
    thr = np.percentile(db, 60) - 6
    i, i_max, need = int(t_from / hop_s), min(len(db), int(t_max / hop_s)), int(quiet / hop_s)
    run = 0
    while i < i_max:
        run = run + 1 if db[i] < thr else 0
        if run >= need:
            return (i - need + 1) * hop_s
        i += 1
    return None


def phrases(db, hop_s=0.02, gap=0.4, min_len=0.5):
    """Sung phrases: voiced runs separated by >= `gap` s of quiet. Returns [(start, end)], threshold."""
    thr = np.percentile(db, 60) - 8
    act = db > thr
    g, out, i, n = int(gap / hop_s), [], 0, len(db)
    while i < n:
        if act[i]:
            j = i
            while j < n and act[j:j + g].any():
                j += 1
            if (j - i) * hop_s >= min_len:
                out.append((i * hop_s, j * hop_s))
            i = j
        i += 1
    return out, thr


def vote(cands):
    vals = sorted((c["start"], name) for name, c in cands.items() if c)
    best = []
    for a, _ in vals:
        grp = [(v, nm) for v, nm in vals if a <= v <= a + AGREE]
        if len(grp) > len(best):
            best = grp
    return best, len(vals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vocals"); ap.add_argument("lyrics"); ap.add_argument("out"); ap.add_argument("--lang", default="uz", choices=["uz", "ru", "kk"])
    a = ap.parse_args()

    raw = load_lines(a.lyrics)
    # слова для выравнивания (на экране остаётся исходный текст); узбекскую кириллицу переводим в латиницу,
    # иначе модель MMS uzb (латиница) не видит буквы ў, қ, ғ, ҳ
    line_words = [(uz_cyr_to_latin(l) if a.lang == "uz" and has_uz_cyrillic(l) else l).split() for l in raw]
    wave, sr = torchaudio.load(a.vocals)
    wave = torchaudio.functional.resample(wave.mean(0, keepdim=True), sr, SR)

    import os, pickle
    cache = a.out + (".candidates.pkl" if a.lang == "uz" else f".candidates.{a.lang}.pkl")
    if os.path.exists(cache) and os.path.getmtime(cache) > max(os.path.getmtime(a.vocals), os.path.getmtime(a.lyrics)):
        A, B, C, D, onsets = pickle.load(open(cache, "rb"))
        print("candidates from cache", cache)
    else:
        print("A/B: multilingual MMS_FA …", flush=True)
        mms = mms_fa_model()
        em_a, wt_a, A = run_model(mms, wave, line_words)
        print(f"C/D: language model ({a.lang}) …", flush=True)
        uzb = LANG_MODEL[a.lang]()
        em_c, wt_c, C = run_model(uzb, wave, line_words)
        anchors = {}
        for i, (x, y) in enumerate(zip(A, C)):
            if x and y and abs(x["start"] - y["start"]) < ANCHOR_OK and x["score"] > 0.5:
                anchors[i] = {"start": (x["start"] + y["start"]) / 2, "end": (x["end"] + y["end"]) / 2}
        B = chunked(mms, em_a, wt_a, line_words, anchors, A)
        D = chunked(uzb, em_c, wt_c, line_words, anchors, C)
        onsets = vocal_onsets(wave)
        pickle.dump((A, B, C, D, onsets), open(cache, "wb"))
    db = db_curve(wave)

    def onset_support(c):
        """An onset right at the start, or (first word swallowed extra singing) an onset inside the first word."""
        if any(abs(o - c["start"]) <= SNAP for o in onsets):
            return min((o for o in onsets if abs(o - c["start"]) <= SNAP), key=lambda o: abs(o - c["start"]))
        inside = [o for o in onsets if c["start"] + 0.3 < o < c["first_word_end"] - 0.2]
        if c["first_word_end"] - c["start"] > 1.2 and inside:
            return inside[-1]
        return None

    def family(*runs):
        rs = [r for r in runs if r]
        if not rs: return None
        k = lambda key: float(np.median([r[key] for r in rs]))
        return {"start": k("start"), "end": k("end"), "first_word_end": k("first_word_end"), "score": k("score"),
                "first_word_score": float(np.median([r["words"][0][2] for r in rs])),
                "last_word_start": float(np.median([r["words"][-1][0] for r in rs]))}

    # --- song rhythm: lines usually start on a regular grid (bars) -------------------------------
    PH, PH_THR = phrases(db)
    fam_all = [{"mms": family(A[i], B[i]), "uzb": family(C[i], D[i])} for i in range(len(raw))]
    agreed = [i for i, f in enumerate(fam_all)
              if f["mms"] and f["uzb"] and abs(f["mms"]["start"] - f["uzb"]["start"]) <= AGREE]
    gaps = [(fam_all[j]["mms"]["start"] - fam_all[i]["mms"]["start"]) for i, j in zip(agreed, agreed[1:]) if j == i + 1]
    gaps = [g for g in gaps if 1.0 < g < 15.0]
    SPACING = float(np.median(gaps)) if len(gaps) >= 3 else None

    def silent(t):
        i0, i1 = int(t / 0.02), int((t + 0.4) / 0.02)
        return i1 <= len(db) and float(db[i0:i1].mean()) < PH_THR - 6

    def rhythm_start(i, cand_starts, prev, done):
        """Phrase start that a (voiced) candidate points to; among several, the one the rhythm expects.
        If every candidate is invalid (silent/degenerate), take the phrase start the rhythm predicts."""
        if SPACING is None:
            return None
        # predict from the previous line only: the first line of a block often has a pickup
        # ("Я не могу, …") before the beat, so "next line − step" points to the wrong phrase
        pred = None
        if done and (not cand_starts or min(cand_starts) - done[-1]["start"] < 2.5 * SPACING):
            pred = done[-1]["start"] + SPACING
        ps = [(a, b) for a, b in PH if a > prev + 0.3]
        near = [(a, b) for a, b in ps if any(abs(a - c) <= 1.2 for c in cand_starts)]
        if near and pred is not None:
            a, b = min(near, key=lambda x: abs(x[0] - pred))
            if abs(a - pred) <= 0.35 * SPACING:
                return (a, b)
        if not cand_starts and pred is not None:
            close = [(a, b) for a, b in ps if abs(a - pred) <= 0.2 * SPACING]
            if close:
                return min(close, key=lambda x: abs(x[0] - pred))
        return None

    norm_t = lambda t: re.sub(r"[^\w]+", " ", t.lower()).strip()
    texts = [norm_t(t) for t in raw]
    agreed_set = set(agreed)
    fam_mid = lambda m: (fam_all[m]["mms"]["start"] + fam_all[m]["uzb"]["start"]) / 2

    def repeat_expect(i, done):
        """Repeated block (chorus): this line's counterpart in an earlier repeat + the offset measured on
        lines of the block where both models agree in both repeats. Returns (time, j) or None."""
        n, best = len(raw), None
        for j in range(i):
            k = i - j
            if texts[j] != texts[i] or done[j]["check"]:
                continue
            lo = i
            while lo - 1 - k >= 0 and texts[lo - 1] == texts[lo - 1 - k]:
                lo -= 1
            hi = i
            while hi + 1 < n and texts[hi + 1] == texts[hi + 1 - k]:
                hi += 1
            offs = [fam_mid(m) - fam_mid(m - k) for m in range(lo, hi + 1)
                    if m != i and m in agreed_set and (m - k) in agreed_set]
            if len(offs) < 2 or max(offs) - min(offs) > AGREE:
                continue
            cand = (len(offs), -k, done[j]["start"] + float(np.median(offs)), j)
            if best is None or cand > best:
                best = cand
        return (best[2], best[3]) if best else None

    result = []
    prev = -1.0
    for i, text in enumerate(raw):
        all_f = {"mms": family(A[i], B[i]), "uzb": family(C[i], D[i])}
        fams = {k: v for k, v in all_f.items() if v and v["start"] > prev + 0.3}
        breath, snap, rep_only = None, None, None
        if len(fams) == 2 and abs(fams["mms"]["start"] - fams["uzb"]["start"]) <= AGREE:
            conf, used = "high", ["mms", "uzb"]          # two independent models agree
        elif (rep := repeat_expect(i, result)) is not None and rep[0] > prev + 0.3 and \
                abs((all_f["mms"] or all_f["uzb"])["start"] - (all_f["uzb"] or all_f["mms"])["start"]) > AGREE:
            # 0) chorus repeat: take the model that lands where the repeat puts the line, else the repeat itself
            near = [k for k, v in fams.items() if abs(v["start"] - rep[0]) <= 0.5]
            if near:
                conf, used = "repeat", near
            else:
                conf, used, phrase_start, phrase_end = "rhythm", [], rep[0], rep[0] + 0.3
                rep_only = (rep[0], result[rep[1]]["end"] - result[rep[1]]["start"])
        else:
            # 1) slip: a model that put this line where the other model has the next/previous line has
            #    slipped by a whole line (typical for repeated lines) -> drop it
            def slipped(k, mutual_check=True):
                if mutual_check and slipped("uzb" if k == "mms" else "mms", False) and \
                        all_f["uzb" if k == "mms" else "mms"]:
                    return False   # both look shifted: symmetric, cannot tell which one slipped
                other = "uzb" if k == "mms" else "mms"
                for d in (1, -1):
                    if 0 <= i + d < len(raw) and all_f[k]:
                        o = fam_all[i + d][other]
                        if o and abs(all_f[k]["start"] - o["start"]) <= AGREE:
                            return True
                return False
            n_before = len(fams)
            fams = {k: v for k, v in fams.items() if not slipped(k)}
            was_slip = len(fams) < n_before
            # a line cannot start in silence
            voiced = [k for k in fams if not silent(fams[k]["start"])] or list(fams)
            # a candidate whose first word has ~zero confidence is a degenerate alignment
            good = [k for k in voiced if fams[k]["first_word_score"] > 0.05] or voiced
            starts = sorted((fams[k]["start"], k) for k in voiced)
            # 2) cover: if a sung phrase starts right at the earlier candidate and runs into the later one,
            #    the later candidate would leave that phrase (a pickup like "Я не могу,") without a line
            cover = None
            if len(starts) == 2 and starts[1][0] - starts[0][0] > AGREE:
                e = starts[0][0]
                if any(abs(x - e) <= SNAP and y - x >= 0.8 and y > e + 0.5 for x, y in PH):
                    cover = starts[0][1]
            sup = {k: onset_support(fams[k]) for k in good}
            with_onset = [k for k in good if sup[k] is not None]
            true_voiced = [k for k in fams if not silent(fams[k]["start"])]
            rh = rhythm_start(i, [fams[k]["start"] for k in true_voiced], prev, result)
            # 3) the only usable candidate sits inside a phrase that began shortly before it: the line
            #    starts where that singing starts
            phrase0 = None
            if len(good) == 1:
                c = fams[good[0]]["start"]
                inside = [x for x, y in PH if prev + 0.3 < x <= c - 0.2 and c - x <= 1.2 and y > c]
                if inside:
                    phrase0 = inside[-1]
            used = []
            if not fams:
                conf = "check"
            elif was_slip and len(fams) == 1:
                conf, used = "slip", list(fams)
            elif cover is not None:
                conf, used = "cover", [cover]
            elif rh is not None:
                conf, used, phrase_start, phrase_end = "rhythm", voiced, rh[0], rh[1]
            elif len(with_onset) == 1:
                conf, used = "medium", with_onset         # decided by a clear voice onset
            elif phrase0 is not None:
                conf, used, phrase_start, phrase_end = "rhythm", good, phrase0, phrase0 + 0.3
            else:
                # the line starts where the singer takes a breath, searched around the voiced candidates
                pool = [fams[k]["start"] for k in voiced]
                breath = breath_rise(db, max(min(pool) - 0.4, prev + 0.3), max(pool) + 0.4)
                used = [max(good, key=lambda k: fams[k]["score"])]
                conf = "breath" if breath is not None else "check"
        if rep_only is not None:
            st, dur = rep_only
            prev = st
            result.append({"text": text, "start": round(st, 3), "end": round(st + max(dur, 0.3), 3), "confidence": "repeat",
                           "check": False, "onset": False,
                           "candidates": {"A": A[i] and round(A[i]["start"], 2), "C": C[i] and round(C[i]["start"], 2)}})
            continue
        if not used:
            # nothing usable: the next phrase after the previous line, or right after it
            nxt = [x for x, _ in PH if x > prev + 0.3]
            start = nxt[0] if nxt else prev + SPACING if SPACING else prev + 3.0
            prev = start
            result.append({"text": text, "start": round(start, 3), "end": round(start + 2.0, 3), "confidence": "check",
                           "check": True, "onset": False, "candidates": {}})
            continue
        if conf == "rhythm":
            start = phrase_start
        else:
            start = breath if breath is not None else float(np.mean([fams[k]["start"] for k in used]))
        if breath is None and conf != "rhythm":
            snap = onset_support({"start": start, "first_word_end": float(np.mean([fams[k]["first_word_end"] for k in used]))})
            if snap is not None:
                start = snap
        end = float(np.mean([fams[k]["end"] for k in used]))
        ends = [v["end"] for v in fams.values()]
        if max(ends) - min(ends) > 1.0:
            end = min(ends)   # the later end stretched the last word over non-lyric sound
        # a model can stretch the last word over the following instrumental: cut at the end of singing
        last_word_start = float(np.mean([fams[k]["last_word_start"] for k in used]))
        ve = voice_end(db, last_word_start + 0.2, end)
        if ve is not None:
            end = ve
        if conf == "rhythm":
            # repeated lines confuse the models' ends too: stay inside one musical line of the grid
            end = max(phrase_end, min(min(ends), start + 0.95 * SPACING))
        end = max(end, start + 0.3)
        prev = start
        result.append({"text": text, "start": round(start, 3), "end": round(end, 3), "confidence": conf,
                       "check": conf == "check", "onset": snap is not None or breath is not None,
                       "candidates": {"A": A[i] and round(A[i]["start"], 2), "B": B[i] and round(B[i]["start"], 2),
                                      "C": C[i] and round(C[i]["start"], 2), "D": D[i] and round(D[i]["start"], 2)}})

    json.dump({"lines": result}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"\n{'#':>2} {'start':>7} {'conf':>7}  A      C     text")
    for i, r in enumerate(result):
        c = r["candidates"]
        print(f"{i:2d} {r['start']:7.2f} {r['confidence']:>7}{'*' if r['onset'] else ' '} "
              f"{(c.get('A') or float('nan')):6.2f} {(c.get('C') or float('nan')):6.2f}  {r['text'][:34]}")
    n = {k: sum(r["confidence"] == k for r in result) for k in ("high", "slip", "cover", "repeat", "rhythm", "breath", "medium", "check")}
    print(f"\nуверенно: {n['high']}, модель съехала на строку: {n['slip']}, по запеву: {n['cover']}, по повтору припева: {n['repeat']}, "
          f"по ритму и фразам: {n['rhythm']}, по вдоху: {n['breath']}, "
          f"по вступлению: {n['medium']}, проверить на слух: {n['check']}" + (f"  (шаг строк ≈{SPACING:.2f} с)" if SPACING else ""))


if __name__ == "__main__":
    main()
