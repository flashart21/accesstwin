"""The four visitors drawn as inline vector shapes, so the app needs no image files and no emoji.
Each person is a group of paths; `scene()` draws all four, `head()` draws one person on their own."""

BODY = "M-10 330 C-8 246 26 222 78 216 C130 222 164 246 166 330Z"
BODY_SHADE = "M96 219 C136 226 164 250 166 330 H112Z"
NECK = "M58 176 H100 V222 C92 240 66 240 58 222Z"
FACE = "M36 112 C36 74 54 58 79 58 C104 58 122 74 122 112 C122 160 104 190 79 190 C54 190 36 160 36 112Z"
FACE_SHADE = "M96 62 C113 70 122 86 122 112 C122 160 104 190 79 190 C98 168 106 120 96 62Z"
EYES = "<circle cx='62' cy='122' r='4.5' fill='#1b1b1b'/><circle cx='97' cy='122' r='4.5' fill='#1b1b1b'/>"
NOSE = "<path d='M80 122 Q86 140 78 143' fill='none' stroke='#5a2c20' stroke-opacity='.5' stroke-width='3' stroke-linecap='round'/>"
MOUTH = "<path d='M66 160 Q79 170 92 160' fill='none' stroke='#5a2c20' stroke-width='4' stroke-linecap='round'/>"

PEOPLE = {
    "sarah": dict(
        shift=8, cloth="#e0a83e", cloth_shade="#c58d28", skin="#c98a63", skin_shade="#a96a48", hair="#2a1a16",
        back="M24 210 C10 110 26 40 80 38 C134 40 148 110 134 210Z",
        front="M34 112 C38 70 60 56 84 58 C108 60 122 82 124 112 C104 104 92 90 86 76 C76 96 54 106 34 112Z",
        details=NOSE + MOUTH
        + "<rect x='42' y='108' width='34' height='26' rx='12' fill='#101614'/>"
        + "<rect x='83' y='108' width='34' height='26' rx='12' fill='#101614'/>"
        + "<path d='M76 117 H83' stroke='#101614' stroke-width='5'/>"),
    "george": dict(
        shift=158, cloth="#7fa7b8", cloth_shade="#628b9d", skin="#efc4a4", skin_shade="#d49f7d", hair="#e9ecea",
        back="M30 128 C20 80 44 44 80 44 C116 44 138 80 128 128Z",
        front="M36 104 C38 78 52 66 66 64 C58 76 48 92 36 104Z M122 104 C120 78 106 66 92 64 C100 76 110 92 122 104Z",
        details=EYES + NOSE
        + "<g fill='none' stroke='#3b4a46' stroke-width='4'><circle cx='62' cy='122' r='15'/>"
        + "<circle cx='97' cy='122' r='15'/><path d='M77 121 H82'/></g>"
        + "<path d='M56 158 C64 148 94 148 102 158 C94 164 64 164 56 158Z' fill='#e9ecea'/>"),
    "emma": dict(
        shift=486, cloth="#a9c9b6", cloth_shade="#8bb09a", skin="#f3cdb2", skin_shade="#dba98a", hair="#a4492b",
        back="M22 186 C12 90 34 38 80 38 C128 38 146 92 136 186 C130 204 116 204 112 190 H46 C42 204 28 204 22 186Z",
        front="M34 118 C36 74 56 56 80 57 C106 58 122 76 124 118 C116 100 110 90 104 82 C84 92 54 92 46 88 "
              "C40 96 36 106 34 118Z",
        details=EYES + NOSE + MOUTH
        + "<path d='M22 266 L78 280 L134 266 V330 H22Z' fill='#ffffff'/>"
        + "<path d='M78 280 L134 266 V330 H78Z' fill='#dfe7e3'/>"),
    "mike": dict(
        shift=300, cloth="#b4513a", cloth_shade="#953e2a", skin="#8a5a3c", skin_shade="#6b4129", hair="#17110f",
        back="M32 118 C24 66 48 40 80 40 C112 40 134 66 126 118Z",
        front="M36 104 C40 70 58 62 80 62 C102 62 118 72 122 104 C112 88 98 82 80 82 C60 82 46 88 36 104Z",
        details=EYES + NOSE + MOUTH
        + "<path d='M150 330 L146 262 C130 252 124 236 128 226 C134 222 142 232 146 238 L142 190 C142 181 154 181 "
          "155 190 L158 180 C160 172 171 173 171 182 L172 186 C176 179 185 182 185 190 L185 196 C190 191 197 195 "
          "196 202 L192 246 C190 256 184 262 182 266 L186 330Z' fill='#8a5a3c'/>"
        + "<path d='M155 190 L158 226 M171 184 L171 224 M185 194 L183 228' fill='none' stroke='#6b4129' "
          "stroke-width='3' stroke-linecap='round'/>"
        + "<path d='M118 196 q-9 12 -2 26 M208 190 q10 12 3 28' fill='none' stroke='#ffffff' stroke-opacity='.75' "
          "stroke-width='4' stroke-linecap='round'/>"),
}
ORDER = ["sarah", "george", "emma", "mike"]  # draw order: Mike's raised hand sits in front


def person(key, shift=None, cls=""):
    p = PEOPLE[key]
    x = p["shift"] if shift is None else shift
    return (f"<g class='{cls}' transform='translate({x} 0)'>"
            f"<path d='{BODY}' fill='{p['cloth']}'/><path d='{BODY_SHADE}' fill='{p['cloth_shade']}'/>"
            f"<path d='{NECK}' fill='{p['skin_shade']}'/><path d='{p['back']}' fill='{p['hair']}'/>"
            f"<path d='{FACE}' fill='{p['skin']}'/>"
            f"<path d='{FACE_SHADE}' fill='{p['skin_shade']}' fill-opacity='.55'/>"
            f"<path d='{p['front']}' fill='{p['hair']}'/>{p['details']}</g>")


def scene(label="Four visitors: Sarah, George, Mike and Emma"):
    groups = "".join(person(k, cls=f"who who-{i}") for i, k in enumerate(ORDER))
    return (f"<svg class='scene' viewBox='0 20 660 310' role='img' aria-label='{label}' "
            f"xmlns='http://www.w3.org/2000/svg'>{groups}</svg>")


def head(key, size=64, bg="#e8f0ec"):
    """One person in a round frame, for rows and lists."""
    return (f"<svg class='head' viewBox='-4 30 170 170' width='{size}' height='{size}' aria-hidden='true' "
            f"xmlns='http://www.w3.org/2000/svg'><circle cx='81' cy='115' r='85' fill='{bg}'/>"
            f"<clipPath id='c-{key}-{size}'><circle cx='81' cy='115' r='85'/></clipPath>"
            f"<g clip-path='url(#c-{key}-{size})'>{person(key, shift=0)}</g></svg>")
