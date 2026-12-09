"""
Deterministic Japanese text with readings.

Everything the benchmark types into the (simulated) editor is a list of
(reading, surface) segments, so that stateful IMEs can be told what was committed
(reading -> surface) while context-based IMEs receive the plain text.

  * teaching sentences : natural sentences with one slot {W} for the new word
  * distractor stream  : grammatical but varied filler built from a small vocabulary
"""

import random
from typing import Iterator, List, Tuple

from .kana import is_hiragana

Segment = Tuple[str, str]  # (reading, surface). reading == "" for punctuation


def _tok(token: str) -> Segment:
    if "/" in token:
        s, r = token.split("/", 1)
        return (r, s)
    if is_hiragana(token):
        return (token, token)
    return ("", token)  # punctuation / brackets


def parse(spec: str) -> List[Segment]:
    return [("{W}", "{W}") if t == "{W}" else _tok(t) for t in spec.split()]


TEACH_TEMPLATES: List[List[Segment]] = [
    parse(s)
    for s in [
        "先週/せんしゅう 、 {W} の 件/けん で 連絡/れんらく が あり ました 。",
        "今日/きょう は {W} について 打ち合わせ/うちあわせ を し ました 。",
        "「 {W} 」 という 名前/なまえ を 資料/しりょう に 書き/かき ました 。",
        "{W} の 話/はなし を 友達/ともだち に 聞き/きき ました 。",
        "明日/あした 、 {W} を 確認/かくにん する 予定/よてい です 。",
        "{W} に 関する/かんする メモ を 机/つくえ の 上/うえ に 置き/おき ました 。",
        "昨日/きのう は {W} の 準備/じゅんび で 忙しかった/いそがしかった です 。",
        "{W} という 言葉/ことば は 初めて/はじめて 聞き/きき ました 。",
    ]
]

# ---- distractor vocabulary (surface/reading) --------------------------------------------
_TIMES = "今朝/けさ 昨日/きのう 今日/きょう 明日/あした 先月/せんげつ 来週/らいしゅう 夜/よる 週末/しゅうまつ 午後/ごご 去年/きょねん 毎朝/まいあさ 昼休み/ひるやすみ".split()
_SUBJECTS = "私/わたし 母/はは 先生/せんせい 友達/ともだち 社長/しゃちょう 兄/あに 学生/がくせい 隣人/りんじん 店員/てんいん 医者/いしゃ 姉/あね 部長/ぶちょう".split()
_PLACES = "駅/えき 公園/こうえん 図書館/としょかん 会社/かいしゃ 学校/がっこう 食堂/しょくどう 病院/びょういん 空港/くうこう 教室/きょうしつ 商店街/しょうてんがい".split()
_OBJECTS = "本/ほん 手紙/てがみ 料理/りょうり 荷物/にもつ 写真/しゃしん 地図/ちず 切符/きっぷ 傘/かさ 財布/さいふ 新聞/しんぶん 弁当/べんとう 書類/しょるい".split()
_VERBS = "読み/よみ 書き/かき 送り/おくり 作り/つくり 見/み 運び/はこび 買い/かい 探し/さがし 渡し/わたし 選び/えらび 洗い/あらい 届け/とどけ".split()
_ADJS = "大きな/おおきな 古い/ふるい 新しい/あたらしい 小さな/ちいさな 重い/おもい 軽い/かるい".split()

VOCAB_SURFACES = frozenset(
    t.split("/")[0] for group in (_TIMES, _SUBJECTS, _PLACES, _OBJECTS, _VERBS, _ADJS) for t in group
)


def _sentence(rng: random.Random) -> List[Segment]:
    t = _tok(rng.choice(_TIMES))
    s = _tok(rng.choice(_SUBJECTS))
    p = _tok(rng.choice(_PLACES))
    o = _tok(rng.choice(_OBJECTS))
    v = _tok(rng.choice(_VERBS))
    a = _tok(rng.choice(_ADJS))
    shape = rng.randrange(3)
    end = [v, _tok("ました"), _tok("。")]
    if shape == 0:
        return [t, _tok("、"), s, _tok("が"), p, _tok("で"), o, _tok("を")] + end
    if shape == 1:
        return [s, _tok("は"), a, o, _tok("を")] + end
    return [t, _tok("は"), p, _tok("で"), a, o, _tok("を")] + end


class DistractorStream:
    """Endless deterministic stream of filler sentences (lists of segments)."""

    def __init__(self, seed: int):
        self._rng = random.Random(seed)

    def __iter__(self) -> Iterator[List[Segment]]:
        return self

    def __next__(self) -> List[Segment]:
        return _sentence(self._rng)


def surface_of(segments: List[Segment]) -> str:
    return "".join(s for _, s in segments)


def teach_sentence(template: List[Segment], word_commits: List[Segment], word_surface: str):
    """Build one teaching sentence.

    Returns (commits, text) where
      commits : ordered (reading, surface) pairs the user committed (readings non-empty)
      text    : the characters that end up in the document
    """
    commits: List[Segment] = []
    text_parts: List[str] = []
    for r, s in template:
        if (r, s) == ("{W}", "{W}"):
            commits.extend(word_commits)
            text_parts.append(word_surface)
        else:
            if r:
                commits.append((r, s))
            text_parts.append(s)
    return commits, "".join(text_parts)
