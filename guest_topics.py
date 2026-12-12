"""In-process guest labels and topic categories for the WhatsApp owner."""

import re
from collections import OrderedDict
from itertools import count
from threading import Lock

DIRECT_ID = re.compile(r"\d+(?::\d+)?@(?:lid|s\.whatsapp\.net)")
GUEST_SELECTOR = re.compile(r"\bguest\s*#?\s*([1-9]\d{0,8})\b", re.IGNORECASE)
PHONE_SELECTOR = re.compile(r"(?<![\w+])(?:\+?[1-9]|0)(?:[ -]?[0-9]){7,14}(?![ -]?\d)")
PHONE_TOPIC_PREFIX = re.compile(
    r"\b(?:topik|obrolan|pembahasan)(?:\s+(?:terakhir|dari|nomor|wa|whatsapp)){0,3}\s*$", re.IGNORECASE,
)
PHONE_TOPIC_SUFFIX = re.compile(
    r"^[\s,:-]*(?:(?:itu|tersebut|lagi|sedang|terakhir|apa yang)\s+)*(?:bahas|dibahas|membahas|ngobrol|bicara)\b",
    re.IGNORECASE,
)
GUEST_REFERENCE = re.compile(r"\bguests?(?=\b|\d)", re.IGNORECASE)
TOPIC_WORD = re.compile(
    r"\b(?:topik|bahas\w*|dibahas|membahas|obrolan|ngobrol|bicara|bicarakan|dibicarakan|"
    r"topic|discuss\w*|talk\w*|chat\w*)\b",
    re.IGNORECASE,
)
TOPIC_REQUEST = re.compile(
    r"\?|(?<!\w)(?:apa|what|which)\b|^\s*(?:cek|lihat|topik|ringkas|show|list)\b",
    re.IGNORECASE,
)
TOPIC_TERMS = {
    "mobil dan otomotif": {"mobil", "otomotif", "kendaraan", "motor", "bengkel", "toyota", "honda", "car", "cars", "automotive", "automovil", "coches", "voiture"},
    "teknologi dan pemrograman": {"python", "javascript", "coding", "programming", "server", "router", "komputer", "laptop", "software", "internet", "teknologi"},
    "olahraga": {"olahraga", "sepakbola", "bola", "football", "soccer", "futsal", "basket", "badminton", "gym", "sport", "sports"},
    "makanan dan minuman": {"makanan", "kuliner", "resep", "masak", "kopi", "restoran", "restaurant", "food", "coffee", "recipe"},
    "perjalanan dan transportasi": {"liburan", "perjalanan", "pesawat", "kereta", "hotel", "wisata", "travel", "flight", "vacation", "trip"},
    "pendidikan": {"sekolah", "belajar", "kampus", "kuliah", "skripsi", "ujian", "school", "study", "course", "university", "exam"},
    "pekerjaan": {"pekerjaan", "kerja", "kantor", "karier", "lowongan", "magang", "interview", "job", "career", "office", "meeting"},
    "hiburan dan hobi": {"musik", "music", "film", "movie", "anime", "game", "gaming", "novel", "buku", "konser", "hobi", "hobby"},
    "kesehatan": {"kesehatan", "dokter", "rumahsakit", "obat", "terapi", "health", "doctor", "hospital", "medicine", "therapy"},
    "keuangan dan bisnis": {"keuangan", "bisnis", "saham", "investasi", "tabungan", "budget", "finance", "stocks", "investment", "business"},
    "keluarga dan hubungan": {"keluarga", "pacar", "teman", "hubungan", "pernikahan", "family", "marriage", "relationship", "friend", "friends"},
    "perangkat dan belanja": {"belanja", "beli", "produk", "ponsel", "handphone", "garansi", "shopping", "buy", "purchase", "warranty"},
    "bahasa dan terjemahan": {"bahasa", "terjemahkan", "terjemahan", "jepang", "korea", "language", "translate", "translation", "japanese"},
    "cuaca dan lingkungan": {"cuaca", "hujan", "banjir", "lingkungan", "weather", "rain", "climate", "environment"},
    "rumah dan properti": {"rumah", "apartemen", "properti", "sewa", "kontrakan", "house", "apartment", "property", "rent"},
}
SCRIPT_TOPIC_TERMS = {
    "mobil dan otomotif": ("\u81ea\u52d5\u8eca", "\u8eca\u306b\u3064\u3044\u3066", "\u30af\u30eb\u30de", "\uc790\ub3d9\ucc28"),
    "makanan dan minuman": ("\u6599\u7406", "\u30ec\u30b7\u30d4", "\uc694\ub9ac"),
    "olahraga": ("\u30b9\u30dd\u30fc\u30c4", "\u30b5\u30c3\u30ab\u30fc", "\ucd95\uad6c"),
    "pendidikan": ("\u5b66\u6821", "\u8a66\u9a13", "\ud559\uad50"),
}


def is_direct_whatsapp_id(value):
    return isinstance(value, str) and DIRECT_ID.fullmatch(value) is not None


def canonical_guest_id(primary, alternate):
    value = alternate if is_direct_whatsapp_id(alternate) and alternate.endswith("@lid") else primary
    user, domain = value.split("@", 1)
    return f"{user.split(':', 1)[0]}@{domain}"


def phone_jid(value):
    digits = re.sub(r"[+ -]", "", value)
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    return digits + "@s.whatsapp.net"


class GuestTopics:
    """Tracks only the last detected category per guest, bounded to this process."""

    def __init__(self):
        self._guests = OrderedDict()
        self._label_ids = count(1)
        self._lock = Lock()

    def record(self, sender, text, alternate=None):
        sender_key = canonical_guest_id(sender, alternate)
        phone = next((
            canonical_guest_id(value, None)
            for value in (sender, alternate)
            if is_direct_whatsapp_id(value) and value.endswith("@s.whatsapp.net")
        ), None)
        words = set(re.findall(r"[^\W_]+", text.casefold()))
        scores = {
            topic: len(words & terms) + sum(phrase in text for phrase in SCRIPT_TOPIC_TERMS.get(topic, ()))
            for topic, terms in TOPIC_TERMS.items()
        }
        category = max(scores, key=scores.get)
        with self._lock:
            guest = self._guests.pop(sender_key, None)
            if phone:
                previous_key = next((key for key, entry in self._guests.items() if entry[2] == phone), None)
                if previous_key is not None:
                    previous = self._guests.pop(previous_key)
                    if guest is None:
                        guest = previous
                    if previous_key.endswith("@lid"):
                        sender_key = previous_key
            label, previous_topic, previous_phone = (
                guest if guest is not None else (next(self._label_ids), None, None)
            )
            self._guests[sender_key] = (
                label, category if scores[category] else previous_topic, phone or previous_phone,
            )
            if len(self._guests) > 100:
                self._guests.popitem(last=False)

    def reply(self, text, verified_owner, *, lookup_possible=False, lookup_lid=None):
        phone_match = next((
            match for match in PHONE_SELECTOR.finditer(text)
            if PHONE_TOPIC_PREFIX.search(text[:match.start()]) or PHONE_TOPIC_SUFFIX.match(text[match.end():])
        ), None)
        if not ((phone_match or GUEST_REFERENCE.search(text)) and TOPIC_WORD.search(text) and TOPIC_REQUEST.search(text)):
            return None
        if not verified_owner:
            return "Ringkasan topik guest hanya tersedia untuk Benaya lewat akun WhatsApp owner."

        if phone_match:
            number = phone_jid(phone_match[0])
            resolved_lid = (
                canonical_guest_id(lookup_lid, None)
                if is_direct_whatsapp_id(lookup_lid) and lookup_lid.endswith("@lid")
                else None
            )
            with self._lock:
                guest = self._guests.get(resolved_lid) if resolved_lid else None
                if guest is None:
                    guest = next((item for item in self._guests.values() if item[2] == number), None)
            if guest:
                _, topic, _ = guest
                return (
                    f"Topik terakhir nomor itu adalah {topic}."
                    if topic else "Topik dari nomor itu belum teridentifikasi."
                )
            if lookup_possible:
                return {"lookup_phone": number}
            return "Belum ada aktivitas dari nomor itu dalam sesi ini."

        selector = GUEST_SELECTOR.search(text)
        with self._lock:
            guests = sorted((label, topic) for label, topic, _ in self._guests.values())
        if selector:
            selected = int(selector[1])
            for label, topic in guests:
                if label == selected:
                    if topic:
                        return f"Topik terakhir yang terdeteksi untuk Guest {label} adalah {topic}."
                    return f"Topik Guest {label} belum teridentifikasi."
            return f"Belum ada aktivitas untuk Guest {selected} dalam sesi ini."

        summaries = [f"- Guest {label}: {topic}" for label, topic in guests if topic]
        if not summaries:
            return "Belum ada topik guest yang terdeteksi dalam sesi ini."
        return "Topik terakhir yang terdeteksi:\n" + "\n".join(summaries[:10])
