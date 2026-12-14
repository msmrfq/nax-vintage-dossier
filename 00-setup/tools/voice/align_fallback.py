#!/usr/bin/env python3
"""Silence-map word alignment fallback (used when pocketsphinx is unavailable).

align_fallback.py audio.wav script.txt out.json -> [{word,start,end}] seconds.

Method (approximate, honest):
1. Detect speech/silence segments from the waveform energy (numpy, no deps beyond the pack).
2. Match the number of script words to speech segments: words are distributed across
   segments in order, each word's duration proportional to its character length,
   stretched to fill its assigned segment. Pauses longer than 0.25 s split segments.
3. Timestamps are therefore APPROXIMATE - exact forced alignment needs pocketsphinx
   (pip install pocketsphinx, or conda install -c conda-forge pocketsphinx).

Output format matches align.py exactly so downstream tools (timeline coding) work.
Prints a warning line 'FALLBACK ALIGNMENT (silence-map): timings are approximate'
so callers can surface the limitation honestly.
"""
import sys, os, re, json, wave, subprocess
import numpy as np

SR = 16000


def load_mono_16k(wav_path: str) -> np.ndarray:
    tmp = os.path.join(os.path.dirname(os.path.abspath(out_path_default())), "_al16.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-ar", str(SR), "-ac", "1", tmp], check=True)
    raw = wave.open(tmp).readframes(10**9)
    os.remove(tmp)
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    return x


def out_path_default():
    return os.environ.get("ALIGN_FALLBACK_TMP", os.path.join(os.path.expanduser("~"), "_vd_align_tmp"))


def speech_segments(x: np.ndarray, min_speech: float = 0.08, min_gap: float = 0.25):
    """Return [(start, end)] of speech in seconds using short-term energy."""
    win = int(0.025 * SR)
    n = len(x) // win
    if n == 0:
        return []
    e = np.sqrt((x[: n * win].reshape(n, win) ** 2).mean(axis=1))
    floor = np.percentile(e, 10)
    peak = np.percentile(e, 95)
    th = floor + 0.12 * (peak - floor) + 1e-4
    voiced = e > th
    segs = []
    i = 0
    while i < n:
        if voiced[i]:
            j = i
            while j < n and (voiced[j] or (j + int(min_gap * SR / win) < n and voiced[j: j + int(min_gap * SR / win)].any())):
                j += 1
            t0, t1 = i * win / SR, j * win / SR
            if t1 - t0 >= min_speech:
                segs.append((t0, t1))
            i = j
        else:
            i += 1
    return segs


def main():
    wav, scr, out = sys.argv[1:4]
    text = open(scr, encoding="utf-8").read()
    words = [w.rstrip(".-") for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.-]*", text.replace("(", " ").replace(")", " "))]
    if not words:
        print("no words in script"); sys.exit(2)

    x = load_mono_16k(wav)
    segs = speech_segments(x)
    if not segs:
        # Entire file treated as one segment (worst case)
        segs = [(0.0, len(x) / SR)]

    print(f"FALLBACK ALIGNMENT (silence-map): {len(segs)} speech segments; timings are approximate")
    print("For exact alignment: pip install pocketsphinx (or conda install -c conda-forge pocketsphinx)")

    # Distribute words across segments: give each segment a share of words
    # proportional to its duration vs total speech duration.
    durs = np.array([b - a for a, b in segs])
    total = durs.sum()
    n = len(words)
    # weight words by length
    w = np.array([max(2, len(s)) for s in words], dtype=float)
    w /= w.sum()
    # target time for each word boundary on the speech timeline
    cum = np.cumsum(w) * total

    res = []
    k = 0  # segment index
    seg_start_t = 0.0  # consumed time within current segment timeline
    # build a piecewise mapping: speech-time -> wall time
    bounds = np.cumsum(durs)  # end of each segment on the speech timeline
    for i, word in enumerate(words):
        t_end = cum[i]
        t_start = cum[i - 1] if i else 0.0
        # find segment containing t_start and t_end (a word may straddle a gap -> clamp into one segment)
        def wall(t):
            si = int(np.searchsorted(bounds, t, side="left"))
            prev = bounds[si - 1] if si else 0.0
            a, b = segs[min(si, len(segs) - 1)]
            return a + (t - prev)
        s = wall(t_start)
        e = wall(t_end)
        if e <= s:
            e = s + 0.05
        res.append({"word": word, "start": round(float(s), 3), "end": round(float(e), 3)})

    json.dump(res, open(out, "w"), indent=1)
    print(f"{len(res)} words aligned (approximate), last end {res[-1]['end']}s")


if __name__ == "__main__":
    main()
