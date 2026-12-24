"""Create Resources/OCR/AsianCharacters-<language>.txt for Japanese, Simplified Chinese
and Traditional Chinese.

PaddleOCR reads these three languages with one shared model. The program uses the lists
to keep only the characters of the selected game language. Run this script again after
adding names or texts in these languages to Resources/.
"""

import json
import unicodedata
from collections.abc import Iterator
from pathlib import Path

RESOURCE_FOLDER = Path(__file__).resolve().parent.parent / "Resources"

# Language codes used as keys in our JSON files and in the list file names.
LANGUAGES = ["jpn", "chi_sim", "chi_tra"]

# Files such as PokemonOCR-jpn.json hold only one language and have its code in the name.
SINGLE_LANGUAGE_FILE_PREFIX = "PokemonOCR-"

# Unicode ranges of the kana letters, first and last included.
KANA_RANGES: list[tuple[int, int]] = [
    (0x3041, 0x3096),  # hiragana
    (0x309D, 0x309F),  # hiragana iteration marks
    (0x30A1, 0x30FA),  # katakana
    (0x30FC, 0x30FF),  # long vowel mark and katakana iteration marks
    (0x31F0, 0x31FF),  # small katakana
    (0xFF66, 0xFF9F),  # half-width katakana
]
# Unicode ranges of the Chinese characters, first and last included.
CHINESE_CHARACTER_RANGES: list[tuple[int, int]] = [
    (0x3400, 0x4DBF),  # extension A
    (0x4E00, 0x9FFF),  # main block
    (0x20000, 0x3FFFF),  # extension B and later
]


def is_in_ranges(character: str, ranges: list[tuple[int, int]]) -> bool:
    return any(first <= ord(character) <= last for first, last in ranges)


def read_encoding_chinese_characters(
    encoding: str, first_bytes: range, second_bytes: range
) -> set[str]:
    """Return the Chinese characters that `encoding` writes as two bytes in the given
    ranges.
    """
    characters: set[str] = set()
    for first_byte in first_bytes:
        for second_byte in second_bytes:
            text = bytes([first_byte, second_byte]).decode(encoding, errors="ignore")
            if len(text) == 1 and is_in_ranges(text, CHINESE_CHARACTER_RANGES):
                characters.add(text)
    return characters


def iterate_strings(json_value: object) -> Iterator[str]:
    """Yield every string value inside `json_value`."""
    if isinstance(json_value, str):
        yield json_value
    elif isinstance(json_value, list):
        for item in json_value:
            yield from iterate_strings(item)
    elif isinstance(json_value, dict):
        for item in json_value.values():
            yield from iterate_strings(item)


def add_resource_characters(
    json_value: object, language_to_characters: dict[str, set[str]]
) -> None:
    """Add the kana and Chinese characters of all texts in `json_value` to the set of
    their language. A text's language is the closest key above it in the JSON tree,
    e.g. "chi_sim" in {"chi_sim": {"bulbasaur": ["妙蛙种子"]}}.
    """
    if isinstance(json_value, list):
        for item in json_value:
            add_resource_characters(item, language_to_characters)
    elif isinstance(json_value, dict):
        for key, item in json_value.items():
            if key not in language_to_characters:
                add_resource_characters(item, language_to_characters)
                continue
            for text in iterate_strings(item):
                # NFKC turns a half-width kana into the normal one, so add both.
                for character in text + unicodedata.normalize("NFKC", text):
                    if is_in_ranges(character, KANA_RANGES + CHINESE_CHARACTER_RANGES):
                        language_to_characters[key].add(character)


def main() -> None:
    # 1. The standard character set of each language.
    # Both bytes of GB2312 and EUC-JP characters are in this range.
    euc_bytes = range(0xA1, 0xFF)
    kana = {chr(code) for first, last in KANA_RANGES for code in range(first, last + 1)}
    language_to_characters: dict[str, set[str]] = {
        # EUC-JP writes the characters of JIS X 0208 as two bytes.
        "jpn": kana | read_encoding_chinese_characters("euc_jp", euc_bytes, euc_bytes),
        "chi_sim": read_encoding_chinese_characters("gb2312", euc_bytes, euc_bytes),
        "chi_tra": read_encoding_chinese_characters(
            "big5", range(0x81, 0xFF), range(0x40, 0xFF)
        ),
    }

    # 2. Characters of our own names and texts, e.g. 椪 is not in GB2312.
    for json_path in RESOURCE_FOLDER.rglob("*.json"):
        json_value = json.loads(json_path.read_text(encoding="utf-8-sig"))
        if json_path.stem.startswith(SINGLE_LANGUAGE_FILE_PREFIX):
            json_value = {json_path.stem.removeprefix(SINGLE_LANGUAGE_FILE_PREFIX): json_value}
        add_resource_characters(json_value, language_to_characters)

    # 3. One character per line, sorted by its Unicode number.
    for language in LANGUAGES:
        characters = sorted(language_to_characters[language])
        output_path = RESOURCE_FOLDER / "OCR" / f"AsianCharacters-{language}.txt"
        output_path.write_bytes("".join(c + "\n" for c in characters).encode("utf-8"))
        print(f"{output_path}: {len(characters)} characters")


if __name__ == "__main__":
    main()
