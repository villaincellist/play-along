"""Run homr, and also write how sure the model was about every note.

Same command line as `homr`. Each note in the MusicXML gets a comment
<!-- conf: rhythm pitch lift --> with the model's probability for the rhythm, the pitch
step and the accidental it chose. Low numbers mark notes the model hesitated on.
Must run with homr's own Python (venv-homr).
"""
import sys
import xml.etree.ElementTree as ET

import numpy as np

from homr.transformer import decoder_inference as di
from homr.transformer.vocabulary import EncodedSymbol
from homr.music_xml import builder as mb
from homr.music_xml import writer as mw


def _softmax_max(logits):
    v = logits[0, -1, :].astype(np.float64)
    v = v - v.max()
    p = np.exp(v)
    p /= p.sum()
    i = int(p.argmax())
    return i, float(p[i])


def generate(self, start_tokens, nonote_tokens, **kwargs):
    if len(start_tokens.shape) == 1:
        start_tokens = start_tokens[None, :]
    out_rhythm = start_tokens
    out_pitch = out_lift = out_articulations = out_slurs = nonote_tokens
    cache, kv_input_names, kv_output_names = self.init_cache()
    output_names = self.output_names + kv_output_names
    context = kwargs["context"]
    context_reduced = kwargs["context"][:, :1]
    symbols = []
    for step in range(self.max_seq_len):
        ctx = context if step == 0 else context_reduced
        b = self.io_binding
        b.bind_cpu_input("rhythms", out_rhythm[:, -1:])
        b.bind_cpu_input("pitchs", out_pitch[:, -1:])
        b.bind_cpu_input("lifts", out_lift[:, -1:])
        b.bind_cpu_input("articulations", out_articulations[:, -1:])
        b.bind_cpu_input("slurs", out_slurs[:, -1:])
        b.bind_cpu_input("context", ctx)
        b.bind_cpu_input("cache_len", np.array([step], dtype=np.int64))
        for name, cache_val in zip(kv_input_names, cache, strict=True):
            b.bind_ortvalue_input(name, cache_val)
        for name in output_names:
            b.bind_output(name, self.device, self.device_id)
        self.net.run_with_iobinding(iobinding=b)
        outputs = b.get_outputs()
        cache = outputs[7:]
        r_i, r_p = _softmax_max(outputs[0].numpy())
        p_i, p_p = _softmax_max(outputs[1].numpy())
        l_i, l_p = _softmax_max(outputs[2].numpy())
        po_i = int(outputs[3].numpy()[:, -1, :].argmax())
        a_i = int(outputs[4].numpy()[:, -1, :].argmax())
        s_i = int(outputs[5].numpy()[:, -1, :].argmax())
        attention = outputs[6].numpy()
        rs, ps, ls = np.array([[r_i]]), np.array([[p_i]]), np.array([[l_i]])
        as_, ss = np.array([[a_i]]), np.array([[s_i]])
        if r_i == self.eos_token:
            break
        sym = EncodedSymbol(
            rhythm=di.detokenize(rs, self.inv_rhythm_vocab)[0],
            pitch=di.detokenize(ps, self.inv_pitch_vocab)[0],
            lift=di.detokenize(ls, self.inv_lift_vocab)[0],
            articulation=di.detokenize(as_, self.inv_articulation_vocab)[0],
            slur=di.detokenize(ss, self.inv_slur_vocab)[0],
            position=di.detokenize(np.array([[po_i]]), self.inv_position_vocab)[0],
            coordinates=attention,
        )
        sym.conf = (r_p, p_p, l_p)
        symbols.append(sym)
        out_lift = np.concatenate((out_lift, ls), axis=-1)
        out_pitch = np.concatenate((out_pitch, ps), axis=-1)
        out_rhythm = np.concatenate((out_rhythm, rs), axis=-1)
        out_articulations = np.concatenate((out_articulations, as_), axis=-1)
        out_slurs = np.concatenate((out_slurs, ss), axis=-1)
    return symbols


di.ScoreDecoder.generate = generate

_orig_note = mb.__dict__[[k for k, v in vars(mb).items() if isinstance(v, type) and hasattr(v, "note")][0]].note
_cls = [v for v in vars(mb).values() if isinstance(v, type) and hasattr(v, "note")][0]


def note(self, symbol, *a, **k):
    n = _orig_note(self, symbol, *a, **k)
    c = getattr(symbol, "conf", None)
    if c is not None:
        n.conf = c
    return n


_cls.note = note
_orig_writer_note = mw._note


def _note(parent, n):
    _orig_writer_note(parent, n)
    c = getattr(n, "conf", None)
    if c is not None:
        parent[-1].append(ET.Comment(" conf: %.4f %.4f %.4f " % c))


mw._note = _note

if __name__ == "__main__":
    from homr.main import main
    sys.exit(main())
