"""Expressive speech controls shared by the editor and local synthesis."""
import re
import numpy as np

# Emotion conditioning, CFG, tempo, final punctuation, and pitch offsets in
# semitones along the voiced portion. Never impose an absolute speaker pitch.
MOODS = {
    "neutral":  (0.50, 0.50, 1.00, "",  (0, 0, 0, 0, 0)),
    "calm":     (0.34, 0.54, 0.93, "",  (0, -0.3, -0.5, -0.6, -1.0)),
    "explain":  (0.46, 0.52, 0.98, "",  (0.1, 0.45, 0, 0.25, -0.6)),
    "question": (0.55, 0.48, 1.00, "?", (0, 0, -0.25, 0.2, 2.3)),
    "surprise": (0.71, 0.40, 1.02, "!", (0.4, 2.5, 1.4, 0.7, -0.1)),
    "excited":  (0.67, 0.42, 1.05, "!", (0.4, 1.25, 0.4, 1.45, 0.3)),
}


def inflect(w, mood, amount, rate=24000, focus=None):
    """Praat overlap-add on the existing F0 track, preserving unvoiced segments."""
    if (mood == 'neutral' and focus is None) or amount == 0:
        return w
    import parselmouth as pm
    from parselmouth.praat import call
    snd = pm.Sound(w, sampling_frequency=rate)
    manip = call(snd, 'To Manipulation', 0.01, 70, 400)
    tier = call(manip, 'Extract pitch tier')
    n = call(tier, 'Get number of points')
    if n < 8:
        return w
    times = np.array([call(tier, 'Get time from index', i+1) for i in range(n)])
    freq = np.array([call(tier, 'Get value at index', i+1) for i in range(n)])
    x = (times-times[0])/(times[-1]-times[0])
    bend = np.interp(x, [0, .24, .52, .78, 1], MOODS[mood][4])
    if mood == "question":
        bend = np.interp(times-times[-1], [-.50, -.28, -.08, 0], [0, -.3, 1.6, 2.3])
    if focus is not None:
        bend += 1.65 * np.exp(-0.5*((times-focus*snd.duration)/0.105)**2)
    call(tier, 'Remove points between', 0, snd.duration)
    for t, f in zip(times, freq * 2**(amount*bend/12)):
        call(tier, "Add point", float(t), float(f))
    call([tier, manip], "Replace pitch tier")
    return call(manip, "Get resynthesis (overlap-add)").values[0].astype('float32')


def lexicon(text, mapping):
    """Replace whole words or phrases once. Never treat user input as regex."""
    if not isinstance(mapping, str) or len(mapping) > 8000:
        raise ValueError('واژه‌نامه خیلی بلند است.')
    terms = {}
    for line in mapping.splitlines():
        if not line.strip():
            continue
        a, _, b = line.partition('=')
        a, b = a.strip(), b.strip()
        if not a or not b or max(len(a), len(b)) > 100 or '=' in b:
            raise ValueError('هر خط واژه‌نامه باید مثل مسواک = مِسواک باشد.')
        terms[a.lower()] = b
    if not terms:
        return text
    pattern = '|'.join(re.escape(x) for x in sorted(terms, key=len, reverse=True))
    return re.sub(r'(?<!\w)(?:' + pattern + r')(?!\w)', lambda m: terms.get(m[0].lower(), m[0]),
                  text, flags=re.IGNORECASE)
