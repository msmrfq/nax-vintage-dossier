---
name: dossier-voice
description: Voiceover for Vintage Dossier PRO - the user either sends their own recording or asks the agent to make it with the platform's voice feature. Covers Stage 5 recording instructions, making the voice when asked, Stage 6 intake (multi-part files, checks), trimming, forced alignment with spoken overrides, mismatch handling, and re-voicing an existing video without breaking sync (warp_to_timeline.py).
user-invocable: true
---
# Vintage Dossier PRO Voiceover Pipeline

**Core Rule**: The user decides - own recording (sections 1-3) or "you make it" (section 1b). **Never make a voiceover unless the user explicitly chose that.**

## 1. Handoff (End of Stage 5, in User's Language)
- Provide `script.md` + `script_spoken.txt` (numbers/symbols spelled as spoken: "1982" → "nineteen eighty-two")
- Instructions:
  - Read `script_spoken.txt` EXACTLY
  - Any voice/TTS tool or own voice
  - Calm, serious documentary narrator
  - Steady pace ~150 words/min
  - Short breath between sentences
  - **No music, no SFX, no reverb** under the voice
  - Quiet room
  - Export MP3 or WAV (44.1/48 kHz)
  - One file best; if split: `vo_01.mp3`, `vo_02.mp3`... in script order

## 1b. When User Says "You Make It"
- Generate from `script_spoken.txt` with the platform's voice feature (e.g., ElevenLabs, OpenAI TTS, system TTS)
- Use the voice the user named; if none, suggest 3 and let them pick
- Calm documentary delivery, ~150 words/min
- Send for approval; redo if asked
- Save to `02-videos/<slug>/voice/`
- Note in STATUS.md: "voiceover made by agent (<tool>, <voice>)"
- Then continue with Section 3 (trim + align)

## 2. Intake (Stage 6, Own Recording)
- Save to `02-videos/<slug>/voice/`
- Multiple parts → convert each to 48 kHz mono WAV, insert 0.35s silence between, join via ffmpeg concat
- Single part → `ffmpeg -i vo.mp3 -ar 48000 -ac 1 vo_full.wav`
- Validate with ffprobe: duration, sample rate, channels
- Check loudness (EBU R128), clipping (peak > -0.3 dBFS), music/noise (silence floor above -45 dB)
- Politely suggest re-record if issues found
- Duration vs script: words / (duration/60) should be 120-190 wpm (video follows voice anyway)

## 3. Trim + Align
```bash
# Trim pauses naturally
python 00-setup/tools/voice/trim.py voice/vo_full.wav voice/
# → voiceover-trimmed.wav/.mp3, cuts.json

# Forced alignment (pocketsphinx)
python 00-setup/tools/voice/align.py voice/voiceover-trimmed.wav script_spoken.txt words.json
# → words.json with word timestamps
```

### Spoken Overrides (`spoken.json`)
- Place next to `script_spoken.txt`
- Keys are case-sensitive as written: `{"Exocet":"exit set","Seventy-four":"seventy four"}`
- UNKNOWN WORDS from align.py → add to `spoken.json`

### Mismatch Handling (User Changed/Skipped Words)
- Compare transcript order with script
- Edit `script_spoken.txt` to match what was actually said (keep note)
- Re-align
- **Never force visuals onto words that were not spoken**

### Verification
- Word count matches
- Silences sit between sentences
- Last word end ~ duration - tail
- Visual events start on `round(word.start * 30)`
- Glides start 0.3-0.5s before the word needing the new place

## 4. Re-voicing an Existing Video
User sends NEW voiceover for a FINISHED video; visuals untouched.
```bash
python 00-setup/tools/voice/warp_to_timeline.py new.wav new_words.json old_words.json out.wav --anchors "word1,word2#2,..." --breaks "word1,word2,..."
```
- **Anchors** = sync-critical words (lock to old times). Format: `word` or `word#N` for Nth occurrence
- **Breaks** = words after which a real pause may be inserted (time map cannot create time from nothing)
- Extra time goes into pauses first; speech tempo stays ~1.0 (clamped 0.8-1.25)
- Re-align output and print per-word offsets in frames
- Key words must be within ±4 frames
- List any speech segment stretched >8% and fix with another break/anchor choice
- Then re-mix (`mix_studio.py`) + `mux.sh` - **no re-render needed**

## Key Files
- Trim: `00-setup/tools/voice/trim.py`
- Align: `00-setup/tools/voice/align.py` (pocketsphinx)
- Warp: `00-setup/tools/voice/warp_to_timeline.py` (rubberband)
- Spoken overrides: `02-videos/<slug>/spoken.json`
- Output: `02-videos/<slug>/voice/words.json`, `voiceover-trimmed.wav`, `voiceover-trimmed.mp3`

## Capability Abstraction
The agent should check for available TTS providers at runtime:
- Platform voice feature (if available)
- ElevenLabs API (if configured)
- System TTS (Windows/macOS/Linux)
- **Fallback**: User records manually

Never assume a specific provider is available. Make TTS generation conditional on detected capabilities.