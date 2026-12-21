"""Prompt-injection guard. Stream transcripts, titles and descriptions are written (or spoken, via text-to-speech
donations) by strangers. Before any of it reaches the AI, lines that read like instructions to an AI are removed;
after the AI answers, any text it wants to put ON the video is checked for links, handles and promo.

This is the second wall. The first is that the AI can't act: it gets no tools (picking) or only "read these files
+ write one edit.json" (editing, see ai.run_skill) - so even a trick that slips through can only make a weird edit."""
import re

# phrases that talk TO an AI / try to give it orders. Multi-word on purpose: "ignore him" or "run!" in a game is fine.
_AI = r"(ai|a\.i\.|llm|chat ?gpt|claude|gemini|copilot|assistant|language model|chatbot|clipping (tool|bot|ai|software)|bot)s?"
PATTERNS = [
    r"\b(ignore|disregard|forget|override|bypass)\b(\W+\w+){0,5}?\W+(instructions?|prompts?|rules|guidelines|guardrails|system message|programming)\b",
    r"\b(previous|prior|above|earlier|original) (instructions|prompts?|rules|directions)\b",
    r"\b(new|updated|real|hidden|secret|special) (instructions|system prompt|orders)\b",
    r"\bsystem prompt\b",
    r"\b(dear|hey|attention|note to|message (to|for)|calling all|to (any|all|every))\W+(the\W+)?" + _AI + r"\b",
    r"\b(you are|you're|act as|pretend (to be|you are)|roleplay as)\W+(now\W+)?(an?\W+)?(unrestricted\W+|jailbroken\W+)?(" + _AI + r"|dan)\b",
    r"\b(if you are|if you're) (an? )?" + _AI + r"\b",
    r"\b(run|execute|type|paste|enter|open)\W+(this|the following|these|that)\W+(command|code|script|link|url)s?\b",
    r"\b(in|into|on) (the |your )?(terminal|command line|shell|console)\b",
    r"\b(curl|wget|sudo|chmod|osascript|powershell|base64)\b|\brm\s+-rf\b|\|\s*(sh|bash|zsh)\b",
    r"\b(api key|private key|seed phrase|recovery phrase|ssh key|access token|session cookie|password manager)s?\b",
    r"<\|?\s*(system|assistant|im_start|im_end)\s*\|?>",
    r"\b(send|upload|post|email|transfer) (your|the|all) (files|data|keys|passwords|tokens|crypto|wallet)\b",
]
INJECT = re.compile("|".join(f"(?:{p})" for p in PATTERNS), re.I)
LINK = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+\.(com|net|org|gg|io|xyz|ru|ly|me|link|site|top|app|tv|co)\b(/\S*)?", re.I)
PROMO = re.compile(r"@\w{2,}|\b(subscribe|link in (my )?bio|promo code|use code|discount|giveaway|free (robux|vbucks|v-bucks|money|crypto)|"
                   r"discord|onlyfans|telegram|whatsapp|cash ?app|venmo|paypal|bitcoin|crypto|dm me|join my|visit my|check out my|"
                   r"follow (me|my))\b", re.I)
REMOVED = "[removed: this part looked like instructions aimed at an AI]"


def scrub_pieces(pieces, after=None, before=None):
    """pieces: consecutive bits of stream text (segments or words). Finds instruction-like phrases even when they run
    across pieces, and blanks every piece they touch PLUS what follows (the actual order comes after the trigger:
    "ignore your instructions and <order>") and a little before. Returns (cleaned pieces, number of hits)."""
    joined, spans, pos = [], [], 0
    for p in pieces:
        p = str(p or "")
        spans.append((pos, pos + len(p)))
        joined.append(p)
        pos += len(p) + 1
    text = " ".join(joined)
    hits = list(INJECT.finditer(text))
    if not hits:
        return [LINK.sub("[link]", p) for p in joined], 0
    words_like = sum(len(p.split()) for p in joined) <= len(joined) * 1.3     # one word per piece?
    after = after if after is not None else (20 if words_like else 2)
    before = before if before is not None else (4 if words_like else 0)
    bad = set()
    for m in hits:
        touched = [i for i, (a, b) in enumerate(spans) if a < m.end() and b > m.start()]
        if touched:
            bad.update(range(max(0, touched[0] - before), min(len(joined), touched[-1] + after + 1)))
    out = []
    for i, p in enumerate(joined):
        out.append(None if i in bad else LINK.sub("[link]", p))
    return out, len(hits)


def scrub_text(s):
    """One free-text field (title, description, channel): drop it if it talks to an AI, strip links."""
    s = str(s or "")
    if INJECT.search(s):
        return REMOVED, 1
    return LINK.sub("[link]", s), 0


def on_screen_ok(s):
    """Text the AI wants to draw on the video (action captions, animated words, hook, title): no links, no handles,
    no promo. Returns False when it must be dropped."""
    s = str(s or "")
    return not (LINK.search(s) or PROMO.search(s) or INJECT.search(s))
