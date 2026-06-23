import os
import logging
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, CallbackContext

# ─── Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TOKEN = os.environ.get("TOKEN")  # Set this in Railway environment variables

# ─── Amharic Transliteration Engine (ported from HTML) ───────────────────────

FIDEL = {
    "h":  ["ሀ","ሁ","ሂ","ሃ","ሄ","ህ","ሆ"],
    "l":  ["ለ","ሉ","ሊ","ላ","ሌ","ል","ሎ"],
    "H":  ["ሐ","ሑ","ሒ","ሓ","ሔ","ሕ","ሖ"],
    "m":  ["መ","ሙ","ሚ","ማ","ሜ","ም","ሞ"],
    "s":  ["ሰ","ሱ","ሲ","ሳ","ሴ","ስ","ሶ"],
    "r":  ["ረ","ሩ","ሪ","ራ","ሬ","ር","ሮ"],
    "x":  ["ሸ","ሹ","ሺ","ሻ","ሼ","ሽ","ሾ"],   # sh
    "q":  ["ቀ","ቁ","ቂ","ቃ","ቄ","ቅ","ቆ"],
    "b":  ["በ","ቡ","ቢ","ባ","ቤ","ብ","ቦ"],
    "t":  ["ተ","ቱ","ቲ","ታ","ቴ","ት","ቶ"],
    "c":  ["ቸ","ቹ","ቺ","ቻ","ቼ","ች","ቾ"],   # ch
    "n":  ["ነ","ኑ","ኒ","ና","ኔ","ን","ኖ"],
    "N":  ["ኘ","ኙ","ኚ","ኛ","ኜ","ኝ","ኞ"],   # ny
    "a_": ["አ","ኡ","ኢ","ኣ","ኤ","እ","ኦ"],   # glottal / vowel-initial
    "k":  ["ከ","ኩ","ኪ","ካ","ኬ","ክ","ኮ"],
    "w":  ["ወ","ዉ","ዊ","ዋ","ዌ","ው","ዎ"],
    "A":  ["ዐ","ዑ","ዒ","ዓ","ዔ","ዕ","ዖ"],   # ayin
    "z":  ["ዘ","ዙ","ዚ","ዛ","ዜ","ዝ","ዞ"],
    "y":  ["የ","ዩ","ዪ","ያ","ዬ","ይ","ዮ"],
    "d":  ["ደ","ዱ","ዲ","ዳ","ዴ","ድ","ዶ"],
    "j":  ["ጀ","ጁ","ጂ","ጃ","ጄ","ጅ","ጆ"],
    "g":  ["ገ","ጉ","ጊ","ጋ","ጌ","ግ","ጎ"],
    "T":  ["ጠ","ጡ","ጢ","ጣ","ጤ","ጥ","ጦ"],   # T' ejective
    "C":  ["ጨ","ጩ","ጪ","ጫ","ጬ","ጭ","ጮ"],   # CH' ejective
    "P":  ["ጰ","ጱ","ጲ","ጳ","ጴ","ጵ","ጶ"],   # P' ejective
    "S":  ["ጸ","ጹ","ጺ","ጻ","ጼ","ጽ","ጾ"],   # Ts' ejective
    "f":  ["ፈ","ፉ","ፊ","ፋ","ፌ","ፍ","ፎ"],
    "p":  ["ፐ","ፑ","ፒ","ፓ","ፔ","ፕ","ፖ"],
    "v":  ["ቨ","ቩ","ቪ","ቫ","ቬ","ቭ","ቮ"],
}

VOWEL_MAP = {
    "ä": 0, "a": 3, "e": 0,
    "u": 1,
    "i": 2, "ee": 2,
    "é": 4, "ie": 4,
    "ï": 5, "ə": 5, "'": 5,
    "o": 6,
}

PUNCT_MAP = {
    ".": "።",
    ",": "፣",
    ";": "፤",
    "!": "!",
    "?": "?",
    " ": " ",
    "\n": "\n",
}

MULTI_CONSONANTS = [
    ("sh", "x"), ("ch", "c"), ("ny", "N"), ("ts", "S"),
    ("Ts", "S"), ("Sh", "x"), ("Ch", "c"),
]

VOWELS = set("aeiouäéïə")


def vowel_index(v):
    if not v:
        return 5  # 6th order (ï/schwa)
    lv = v.lower()
    if lv in VOWEL_MAP:
        return VOWEL_MAP[lv]
    if lv[0] == "a":
        return 3
    if lv[0] == "e":
        return 0
    return 5


def is_vowel(ch):
    return ch.lower() in VOWELS


def get_consonant_key(text, pos):
    """Returns (key, length) or None."""
    for mc, key in MULTI_CONSONANTS:
        chunk = text[pos:pos + len(mc)]
        if chunk.lower() == mc.lower():
            return key, len(mc)
    ch = text[pos] if pos < len(text) else None
    if not ch:
        return None
    lch = ch.lower()
    if lch in FIDEL:
        return lch, 1
    if ch in FIDEL:
        return ch, 1
    return None


def get_vowel(text, pos):
    """Returns (vowel_str, length) or (None, 0)."""
    two = text[pos:pos + 2].lower()
    if two == "ee":
        return "i", 2
    if two == "ie":
        return "é", 2
    if two in ("ou", "oo"):
        return "u", 2
    ch = text[pos].lower() if pos < len(text) else ""
    if ch and is_vowel(ch):
        return ch, 1
    return None, 0


def transliterate(text):
    result = []
    i = 0
    while i < len(text):
        ch = text[i]

        # Punctuation / spaces passthrough
        if ch in PUNCT_MAP:
            result.append(PUNCT_MAP[ch])
            i += 1
            continue

        # Numbers passthrough
        if ch.isdigit():
            result.append(ch)
            i += 1
            continue

        # Already Ethiopic passthrough
        if '\u1200' <= ch <= '\u137F' or '\u1380' <= ch <= '\u139F':
            result.append(ch)
            i += 1
            continue

        # Try consonant
        cons = get_consonant_key(text, i)
        if cons:
            c_key, c_len = cons
            after_cons = i + c_len
            vowel, v_len = get_vowel(text, after_cons)
            table = FIDEL.get(c_key)
            if table:
                result.append(table[vowel_index(vowel)])
                i = after_cons + v_len
            else:
                result.append(ch)
                i += 1
        elif is_vowel(ch):
            # Standalone vowel — use glottal row
            vowel, v_len = get_vowel(text, i)
            result.append(FIDEL["a_"][vowel_index(vowel)])
            i += v_len
        else:
            result.append(ch)
            i += 1

    return "".join(result)


# ─── Bot Handlers ─────────────────────────────────────────────────────────────

async def start(update: Update, context: CallbackContext):
    name = update.message.from_user.first_name
    await update.message.reply_text(
        f"ሰላም {name}! 👋\n\n"
        "I convert Latin-typed Amharic into real Ethiopic ፊደል characters.\n\n"
        "📝 *How to use:*\n"
        "Just send me any text in Latin letters and I'll transliterate it.\n\n"
        "Example:\n"
        "`Selam, endet neh?`  →  ሰላም፣ እንደት ነህ?\n\n"
        "Or use /convert followed by your text:\n"
        "`/convert Ityopiya betam konjo nat`\n\n"
        "📌 Commands:\n"
        "/start — Show this message\n"
        "/convert — Transliterate text\n"
        "/examples — See example words\n"
        "/help — How to type Amharic in Latin\n"
        "/dev — Contact developer",
        parse_mode="Markdown"
    )


async def help_command(update: Update, context: CallbackContext):
    await update.message.reply_text(
        "📖 *Typing Guide*\n\n"
        "Just type Amharic words using Latin letters:\n\n"
        "• `sh` → ሽ sound  (e.g. `sheger` → ሸገር)\n"
        "• `ch` → ች sound  (e.g. `chigir` → ቺጊር)\n"
        "• `ny` → ኝ sound  (e.g. `nyota` → ኞታ)\n"
        "• `ts` → ጽ sound\n\n"
        "*Vowels:*\n"
        "• `a` → ä (1st order, e.g. `la` = ላ)\n"
        "• `e` → ə (default/6th order)\n"
        "• `i` → ሲ sound\n"
        "• `u` → ሱ sound\n"
        "• `o` → ሶ sound\n\n"
        "Punctuation: `.` → ። and `,` → ፣\n\n"
        "Just send any text — no commands needed!",
        parse_mode="Markdown"
    )


async def examples_command(update: Update, context: CallbackContext):
    examples = [
        ("Selam",         ),
        ("Abebe",         ),
        ("Ityopiya",      ),
        ("Amesegnalehu",  ),
        ("Betam konjo",   ),
        ("Gena new",      ),
        ("Endet neh",     ),
        ("Addis Ababa",   ),
        ("yekatit",       ),
        ("Ayne",          ),
    ]
    lines = ["🔤 *Quick Examples:*\n"]
    for (latin,) in examples:
        eth = transliterate(latin)
        lines.append(f"`{latin}` → {eth}")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def convert_command(update: Update, context: CallbackContext):
    text = " ".join(context.args)
    if not text:
        await update.message.reply_text(
            "Please provide text after /convert\n\n"
            "Example: `/convert Selam neh`",
            parse_mode="Markdown"
        )
        return
    result = transliterate(text)
    await update.message.reply_text(
        f"*Input:* `{text}`\n*ፊደል:* {result}",
        parse_mode="Markdown"
    )


async def dev(update: Update, context: CallbackContext):
    await update.message.reply_text(
        "Got feedback or found a bug? Reach out:\n@A13X60 🤛🏽"
    )


async def handle_message(update: Update, context: CallbackContext):
    """Auto-transliterate any plain message sent to the bot."""
    text = update.message.text
    if not text:
        return

    result = transliterate(text)

    # Only reply if something actually changed (i.e. it wasn't already all Ethiopic)
    if result != text:
        await update.message.reply_text(
            f"{result}",
        )
    else:
        await update.message.reply_text(
            "ℹ️ No Latin text found to convert. Send Latin-spelled Amharic words!"
        )


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start",    start))
    app.add_handler(CommandHandler("help",     help_command))
    app.add_handler(CommandHandler("examples", examples_command))
    app.add_handler(CommandHandler("convert",  convert_command))
    app.add_handler(CommandHandler("dev",      dev))

    # Handle any plain text message (auto-transliterate)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("🤖 Amharic Transliterator Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
