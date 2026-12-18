# Test pieces for the scanner (our own engravings, public-domain tunes). Absolute LilyPond pitches.
P = {
 "bach": dict(clef="bass", key="g \\major", time="4/4", bars=[
   "g,16 d b a b d b d g, d b a b d b d",
   "g,16 e c' b c' e c' e g, e c' b c' e c' e",
   "g,16 fis c' b c' fis c' fis g, fis c' b c' fis c' fis",
   "g,16 g b a b g b g g, g b a b g b fis",
   "g,16 e b a g fis g e d cis b, a, d' cis' b a",
   "g16 fis e d e cis d e fis g a b a g fis e",
 ]),
 "bella": dict(clef="treble", key="a \\minor", time="4/4", bars=[
   "r2 r8 e'8 a' b'", "c''8 a'4. r8 e' a' b'", "c''8 a'4.~ a'8 e' a' b'", "c''4 b'8 a' c''4 b'8 a'",
   "e''4 e'' e''8 d'' e'' f''", "f''2 r8 f'' e'' d''", "f''8 e''4.~ e''4 r", "r1",
 ]),
 "waltz": dict(clef="treble", key="bes \\major", time="3/4", bars=[
   "f'4 bes'4. c''8", "d''2 bes'4", "es''4. d''8 c''4", "bes'2 r4",
   "a'4 c''4. es''8", "d''2.", "c''8 bes' a'4 g'", "f'2 r4",
 ]),
}
