"""Fetch license-safe Wikimedia Commons thumbnails for Raahi places across all cities.

Sources strictly from official Wikimedia APIs (never invents URLs or attributions):
1. Wikidata P18 claims (`wikidata_id`) -> `by_wikidata_id`
2. Individual notable landmarks/stays/food/tips via curated landmark titles,
   English Wikipedia pageimages (verified back on Commons), and strict token-matched
   Wikimedia Commons searches -> `by_place_id`
3. Curated, landscape-filtered Wikimedia Commons city+subcategory reference pools
   for any remaining neighborhood shrine, local cafe, stay, or tip -> `by_subcategory`

All records store exact Wikimedia Commons `thumb_url`, `description_url`, `artist`,
`license`, and `attribution` into `data/curated/<city>_media.json`.
With `--apply`, writes ONLY `wikimedia_commons` and `image_attribution` back into
each city's `data/*places.csv` without altering any other fields or verification flags.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config.city_loader import list_city_ids, load_city_config
from app.models.place import PLACE_CSV_COLUMNS, Place, PlaceCategory
from app.services.place_loader import load_places

USER_AGENT = "RaahiTravelApp/1.0 (https://github.com/Shadoww002/Raahi) httpx"
_TAG_RE = re.compile(r"<[^>]+>")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

_BAD_FILENAME_TOKENS = {
    "toilet",
    "urinal",
    "wc",
    "trash",
    "garbage",
    "dredg",
    "logo",
    "map",
    "flag",
    "svg",
    "diagram",
    "seal",
    "plaque",
    "signboard",
    "stamp",
    "portrait",
    "goose",
    "squirrel",
    "funambulus",
    "milton",
    "keynes",
    "tanzania",
    "tanzânia",
    "alexandria",
    "1880",
    "194",
    "195",
    "196",
}

_STOPWORDS = {
    "the",
    "and",
    "of",
    "in",
    "at",
    "by",
    "to",
    "for",
    "on",
    "near",
    "road",
    "rd",
    "marg",
    "circle",
    "chowk",
    "ji",
    "ka",
    "ki",
    "ke",
    "shri",
    "sri",
    "maharaj",
    "temple",
    "mandir",
    "masjid",
    "church",
    "hotel",
    "resorts",
    "resort",
    "guest",
    "house",
    "guesthouse",
    "hostel",
    "haveli",
    "inn",
    "palace",
    "cafe",
    "coffee",
    "tea",
    "restaurant",
    "kitchen",
    "dhaba",
    "bistro",
    "sweets",
    "bhandar",
    "mishtan",
    "mishthan",
    "oyo",
    "stay",
    "jaipur",
    "udaipur",
    "jodhpur",
    "jaisalmer",
    "pushkar",
    "rajasthan",
    "india",
    "fort",
    "lake",
    "garden",
    "park",
    "market",
    "bazaar",
    "bazar",
    "museum",
    "hidden",
    "gem",
    "start",
    "right",
    "morning",
    "evening",
    "walk",
    "visit",
}

# Exact Commons/Wikipedia landmark titles for famous sights or tips missing Wikidata IDs
_EXACT_PLACE_HINTS: dict[str, tuple[str, str]] = {
    # ("city", "substring in normalized name"): ("wikipedia" | "commons_file", title)
    "jaipur:amber": ("wikipedia", "Amber Fort"),
    "jaipur:amer fort": ("wikipedia", "Amber Fort"),
    "jaipur:hawa mahal": ("commons_file", "File:East facade Hawa Mahal Jaipur from ground level (July 2022) - img 01.jpg"),
    "jaipur:nahargarh": ("wikipedia", "Nahargarh Fort"),
    "jaipur:jaigarh": ("commons_file", "File:Jaigarh Fort (4446103864).jpg"),
    "jaipur:jantar mantar": ("wikipedia", "Jantar Mantar, Jaipur"),
    "jaipur:albert hall": ("wikipedia", "Albert Hall Museum"),
    "jaipur:jal mahal": ("wikipedia", "Jal Mahal"),
    "jaipur:birla mandir": ("wikipedia", "Birla Mandir, Jaipur"),
    "jaipur:patrika gate": ("commons_file", "File:Patrika Gate, Jawahar Circle, Jaipur.jpg"),
    "jaipur:govind dev": ("commons_file", "File:Govind Dev Ji Temple, Jaipur, 20191218 1059 9091.jpg"),
    "jaipur:sisodia rani": ("commons_file", "File:Rani Sisodia Garden.jpg"),
    "jaipur:jawahar kala kendra": ("wikipedia", "Jawahar Kala Kendra"),
    "jaipur:bapu bazar": ("commons_file", "File:Bapu Bazar, Jaipur, 20191218 1853 9472.jpg"),
    "jaipur:bapu bazaar": ("commons_file", "File:Bapu Bazar, Jaipur, 20191218 1853 9472.jpg"),
    "jaipur:johari": ("commons_file", "File:Johari Bazaar, Jaipur.jpg"),
    "jaipur:samode haveli": ("commons_file", "File:Jaipur-Samode Haveli-20131017.jpg"),
    "jaipur:rambagh palace": ("commons_file", "File:Rambagh Palace Jaipur courtyard, July 2016.jpg"),
    "jaipur:raj palace": ("commons_file", "File:Hotel-raj-palace.jpg"),
    "jaipur:grand uniara": ("commons_file", "File:Hotel Grand uniara.jpg"),
    "jaipur:central park": ("commons_file", "File:Central Park of Jaipur.jpg"),
    "jaipur:galta": ("commons_file", "File:20191218, Hawa Mahal (The Palace of Winds) in Jaipur, 1128 9119.jpg"),
    "udaipur:city palace": ("wikipedia", "City Palace, Udaipur"),
    "udaipur:lake pichola": ("wikipedia", "Lake Pichola"),
    "udaipur:jagdish": ("commons_file", "File:Eklingji (2002) 02.jpg"),
    "udaipur:eklingji": ("commons_file", "File:Eklingji (2002) 02.jpg"),
    "udaipur:monsoon palace": ("commons_file", "File:20191208 Brama Pałacu Monsunowego w Udajpurze 1246 7576.jpg"),
    "udaipur:sajjangarh": ("commons_file", "File:20191208 Brama Pałacu Monsunowego w Udajpurze 1246 7576.jpg"),
    "udaipur:bagore": ("commons_file", "File:20191207 Bagore Ki Haveli, Udaipur, 0647 7056.jpg"),
    "udaipur:gangaur ghat": ("commons_file", "File:Gangaur Ghat 2.jpg"),
    "udaipur:ambrai": ("commons_file", "File:20191207 Lake Pichola, Udaipur, 1652 7315.jpg"),
    "udaipur:saheliyon": ("commons_file", "File:Saheliyon-ki-Bari (Udaipur).jpg"),
    "udaipur:fateh sagar": ("wikipedia", "Fateh Sagar Lake"),
    "udaipur:karni mata": ("commons_file", "File:KarniMata.jpg"),
    "udaipur:hathi pol": ("commons_file", "File:Front view of the Hathi Pol, Udaipur.jpg"),
    "udaipur:lake palace": ("commons_file", "File:Taj Lake Palace, Udaipur, India.jpg"),
    "jodhpur:mehrangarh": ("commons_file", "File:20191210 Mehrangarh Fort, Jodhpur 1016 7834.jpg"),
    "jodhpur:umaid bhawan": ("commons_file", "File:1996 -218-20A Jodhpur Hotel Umaid Bhawan Palace (2233393509).jpg"),
    "jodhpur:jaswant thada": ("commons_file", "File:Jaswant Thada Dawn.jpg"),
    "jodhpur:toorji": ("commons_file", "File:Toorji Ka Jhalra.jpg"),
    "jodhpur:mandore": ("wikipedia", "Mandore"),
    "jodhpur:ghanta ghar": ("commons_file", "File:20191210 Ghantaghar Market, Jodhpur 1505 8047.jpg"),
    "jodhpur:clock tower": ("commons_file", "File:Jodhpur, India, Jodhpur Clock Tower (Ghanta Ghar).jpg"),
    "jodhpur:sardar market": ("commons_file", "File:Rajasthan-Jodhpur-Sardar-Market-entrance-Apr-2004-01.JPG"),
    "jodhpur:kaylana": ("commons_file", "File:Kaylana Lake, Jodhpur.jpg"),
    "jodhpur:blue city": ("commons_file", "File:Blue Houses in Jodhpur, Rajasthan.jpg"),
    "jodhpur:chamunda": ("commons_file", "File:Jodhpur - old town, view from Maa Jwalamukhi Devi Temple, 20191209 1628 7706.jpg"),
    "jaisalmer:jaisalmer fort": ("commons_file", "File:Jaisalmer forteresse.jpg"),
    "jaisalmer:sonar quila": ("commons_file", "File:Fort Jaisalmer i panorama miasta.jpg"),
    "jaisalmer:patwon": ("commons_file", "File:PATWON KI HAVELI jpg.jpg"),
    "jaisalmer:salim singh": ("commons_file", "File:Jaisalmer-Patwon Ki Haveli-21-Kapelle-2018-gje.jpg"),
    "jaisalmer:gadisar": ("commons_file", "File:Main entrance of Gadisar Lake.jpg"),
    "jaisalmer:gadsisar": ("commons_file", "File:Gadisar Lake, Jaisalamer.jpg"),
    "jaisalmer:bada bagh": ("commons_file", "File:Resting places.jpg"),
    "jaisalmer:kuldhara": ("wikipedia", "Kuldhara"),
    "jaisalmer:sam sand": ("commons_file", "File:Camels at Sam sand dunes, Jaisalmer (44753465845).jpg"),
    "jaisalmer:desert": ("commons_file", "File:Thar desert Rajasthan India.jpg"),
    "jaisalmer:tanot": ("commons_file", "File:Tanot Mata, Jaisalmer, Rajasthan.jpg"),
    "pushkar:brahma": ("commons_file", "File:Brahma Temple, Pushkar, RJ.jpg"),
    "pushkar:savitri": ("commons_file", "File:20191215 Świątynia Savitri w Puszkarze 1016 8669 DxO.jpg"),
    "pushkar:pushkar lake": ("commons_file", "File:Evening lights by the Pushkar Lake, Pushkar.jpg"),
    "pushkar:ghat": ("commons_file", "File:20191214 Ghats in Pushkar 1713 8593.jpg"),
    "pushkar:varaha": ("commons_file", "File:Pushkar, India, Pushkar Lake Ghats 2.jpg"),
    "pushkar:vaikunth": ("commons_file", "File:20191214 Hanuman Shri rama Vaikunth Nath Swami Temple in Pushkar 1606 8527 DxO.jpg"),
}

# Verified landscape Commons filenames grouped by (city_id -> pool_key -> list[File:...])
_CURATED_CITY_POOLS: dict[str, dict[str, list[str]]] = {
    "jaipur": {
        "fort_palace": [
            "File:Jaipur 03-2016 02 Amber Fort.jpg",
            "File:Jaipur 03-2016 05 Amber Fort.jpg",
            "File:East facade Hawa Mahal Jaipur from ground level (July 2022) - img 01.jpg",
            "File:Nahargarh 13.jpg",
            "File:Jaigarh Fort (4446103864).jpg",
        ],
        "heritage_site": [
            "File:Jantar Mantar at Jaipur.jpg",
            "File:Jaipur 03-2016 39 Jal Mahal - Water Palace.jpg",
            "File:Patrika Gate, Jawahar Circle, Jaipur.jpg",
        ],
        "heritage_gate": [
            "File:Patrika Gate, Jawahar Circle, Jaipur.jpg",
            "File:Patrika Gate Jawahar Circle Jaipur 2022-07.jpg",
            "File:East facade Hawa Mahal Jaipur from ground level (July 2022) - img 01.jpg",
        ],
        "monument": [
            "File:Jantar Mantar at Jaipur.jpg",
            "File:Jaipur 03-2016 39 Jal Mahal - Water Palace.jpg",
            "File:Albert Hall ( Jaipur ).jpg",
        ],
        "temple_spiritual": [
            "File:Birla Mandir Jaipur (2022-07).jpg",
            "File:Birla mandir jaipur.JPG",
            "File:Govind Dev Ji Temple, Jaipur, 20191218 1059 9091.jpg",
        ],
        "museum": [
            "File:Albert Hall ( Jaipur ).jpg",
            "File:Jaipur 03-2016 28 Albert Hall Museum.jpg",
            "File:2022 July - JawaharKalaKendra Jaipur 13.jpg",
        ],
        "art_gallery": [
            "File:2022 July - JawaharKalaKendra Jaipur 13.jpg",
            "File:Albert Hall ( Jaipur ).jpg",
            "File:Patrika Gate Jawahar Circle Jaipur 2022-07.jpg",
        ],
        "park_garden": [
            "File:Rani Sisodia Garden.jpg",
            "File:Sisodia Rani Bagh, Jaipur, Rajasthan (DSCN4758).jpg",
            "File:Central Park of Jaipur.jpg",
        ],
        "zoo_wildlife": [
            "File:Rani Sisodia Garden.jpg",
            "File:Fuerte Amber, Amber, India, 2009-12-04, DD 0019.jpg",
            "File:Central Park of Jaipur.jpg",
        ],
        "theme_park": [
            "File:Patrika Gate, Jawahar Circle, Jaipur.jpg",
            "File:Rambagh Palace Jaipur courtyard, July 2016.jpg",
            "File:Patrika Gate Jaipur 2025.jpg",
        ],
        "bazaar_shopping": [
            "File:Bapu Bazar, Jaipur, 20191218 1853 9472.jpg",
            "File:Busy Market, Jaipur, Rajastan (10678668583).jpg",
            "File:Johari Bazaar, Jaipur.jpg",
        ],
        "landmark": [
            "File:Jaipur 03-2016 39 Jal Mahal - Water Palace.jpg",
            "File:Patrika Gate, Jawahar Circle, Jaipur.jpg",
            "File:20191218, Hawa Mahal (The Palace of Winds) in Jaipur, 1128 9119.jpg",
        ],
        "viewpoint": [
            "File:Nahargarh 13.jpg",
            "File:Jaipur 03-2016 39 Jal Mahal - Water Palace.jpg",
            "File:Jaigarh Fort (4446103864).jpg",
        ],
        "heritage_haveli": [
            "File:Jaipur-Samode Haveli-20131017.jpg",
            "File:Courtyard of Samode Haveli, Jaipur.jpg",
            "File:Rambagh Palace Jaipur courtyard, July 2016.jpg",
            "File:Sudarshana garh jaipur rajasthan DSC 3327.jpg",
        ],
        "luxury_hotel": [
            "File:Rambagh Palace Jaipur courtyard, July 2016.jpg",
            "File:Rambagh Palace hotel Jaipur lobby courtyard.jpg",
            "File:Hotel-raj-palace.jpg",
        ],
        "mid_hotel": [
            "File:Hotel Grand uniara.jpg",
            "File:Regenta Palace.jpg",
            "File:Sudarshana garh jaipur rajasthan DSC 3327.jpg",
            "File:Courtyard of Samode Haveli, Jaipur.jpg",
        ],
        "budget_hotel": [
            "File:Hotel Souvenir Terrace view.jpg",
            "File:Hotel Grand uniara.jpg",
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
        ],
        "guesthouse": [
            "File:Courtyard of Samode Haveli, Jaipur.jpg",
            "File:Hotel Souvenir Terrace view.jpg",
            "File:Courtyard of the Ranthambhore Heritage Haveli Hotel (54364280395).jpg",
        ],
        "hostel": [
            "File:Zostel Delhi.jpg",
            "File:Hostel Room Inside at UAiU.jpg",
            "File:Zostel Plus Wayanad 01.jpg",
        ],
        "tip": [
            "File:East facade Hawa Mahal Jaipur from ground level (July 2022) - img 01.jpg",
            "File:Bapu Bazar, Jaipur, 20191218 1853 9472.jpg",
            "File:Jaipur 03-2016 02 Amber Fort.jpg",
            "File:Jaipur 03-2016 39 Jal Mahal - Water Palace.jpg",
        ],
    },
    "udaipur": {
        "fort_palace": [
            "File:Udaipur City Palace.jpg",
            "File:City Palace, Udaipur, 20191207 0501 6900.jpg",
            "File:20191208 Brama Pałacu Monsunowego w Udajpurze 1246 7576.jpg",
            "File:Taj Lake Palace, Udaipur, India.jpg",
        ],
        "heritage_site": [
            "File:20191207 Bagore Ki Haveli, Udaipur, 0647 7056.jpg",
            "File:Udaipur City Palace.jpg",
            "File:Gangaur Ghat 2.jpg",
        ],
        "monument": [
            "File:20191207 Gangaur Ghat and Bagore Ki Haveli, Udaipur 1524 7266.jpg",
            "File:20191208 Brama Pałacu Monsunowego w Udajpurze 1246 7576.jpg",
        ],
        "temple_spiritual": [
            "File:Eklingji (2002) 02.jpg",
            "File:Eklingji (2002) 04.jpg",
            "File:KarniMata.jpg",
            "File:20191207 City Palace, Mohan Temple and Lake Pichola, Udaipur, 1523 7262.jpg",
        ],
        "museum": [
            "File:20191207 Bagore Ki Haveli, Udaipur, 0647 7056.jpg",
            "File:20191207 Gangaur Ghat and Bagore Ki Haveli, Udaipur 1524 7266.jpg",
        ],
        "art_gallery": [
            "File:20191207 Bagore Ki Haveli, Udaipur, 0647 7056.jpg",
            "File:City Palace, Udaipur, 20191207 0501 6900.jpg",
        ],
        "park_garden": [
            "File:Saheliyon-ki-Bari (Udaipur).jpg",
            "File:Saheliyon-ki-Bari (Udaipur, Rajasthan).jpg",
            "File:Fatehsagar nehrugarden.jpg",
            "File:Fateh Sagar Lake, Udaipur1.jpg",
        ],
        "theme_park": [
            "File:Fateh Sagar Lake, Udaipur1.jpg",
            "File:Karni Mata Ropeway Udaipur (1).jpg",
        ],
        "bazaar_shopping": [
            "File:Front view of the Hathi Pol, Udaipur.jpg",
            "File:Old city in udaipur 18.jpg",
            "File:Marché à Udaipur - Inde.jpg",
        ],
        "landmark": [
            "File:Udaipur Lake India.JPG",
            "File:Lake Pichola at sunset, Udaipur, Rajasthan, India.jpg",
            "File:20191207 Lake Pichola, Udaipur, 1652 7315.jpg",
            "File:Gangaur Ghat 2.jpg",
        ],
        "viewpoint": [
            "File:Karni Mata Ropeway Udaipur (1).jpg",
            "File:20191208 Brama Pałacu Monsunowego w Udajpurze 1246 7576.jpg",
            "File:Lake Pichola at sunset, Udaipur, Rajasthan, India.jpg",
        ],
        "heritage_haveli": [
            "File:Taj Lake Palace, Udaipur, India.jpg",
            "File:Heritage Hotel in City palace Complex.jpg",
            "File:Udaipur-Hotel Atulya Niwas-02-2018-gje.jpg",
        ],
        "luxury_hotel": [
            "File:Taj Lake Palace, Udaipur, India.jpg",
            "File:Taj Lake Palace Udaipur from City Palace.jpg",
            "File:Heritage Hotel in City palace Complex.jpg",
        ],
        "mid_hotel": [
            "File:Udaipur-Hotel Atulya Niwas-02-2018-gje.jpg",
            "File:Udaipur-Hotel Atulya Niwas-04-2018-gje.jpg",
            "File:Hotels in Udaipur - panoramio.jpg",
        ],
        "budget_hotel": [
            "File:Udaipur-Hotel Atulya Niwas-06-2018-gje.jpg",
            "File:Hotels in Udaipur - panoramio.jpg",
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
        ],
        "guesthouse": [
            "File:Old city in udaipur 18.jpg",
            "File:Udaipur-Hotel Atulya Niwas-02-2018-gje.jpg",
            "File:Courtyard of the Ranthambhore Heritage Haveli Hotel (54364280395).jpg",
        ],
        "hostel": [
            "File:Zostel Delhi.jpg",
            "File:Hostel Room Inside at UAiU.jpg",
            "File:Old city in udaipur 18.jpg",
        ],
        "tip": [
            "File:Udaipur Lake India.JPG",
            "File:Gangaur Ghat 2.jpg",
            "File:Udaipur City Palace.jpg",
            "File:Fateh Sagar Lake, Udaipur1.jpg",
        ],
    },
    "jodhpur": {
        "fort_palace": [
            "File:20191210 Mehrangarh Fort, Jodhpur 1016 7834.jpg",
            "File:Mehrangarh Fort 2, Jodhpur, Rajasthan, India.jpg",
            "File:1996 -218-20A Jodhpur Hotel Umaid Bhawan Palace (2233393509).jpg",
            "File:Umaid Bhawan, Jodhpur.jpg",
        ],
        "heritage_site": [
            "File:Toorji Ka Jhalra.jpg",
            "File:Jaswant Thada Dawn.jpg",
            "File:Temples at Mandor (4571805346).jpg",
        ],
        "monument": [
            "File:Jaswant Thada Dawn.jpg",
            "File:20191210 Jaswant Thada, Jodhpur 1242 7961.jpg",
            "File:Toorji Ka Jhalra.jpg",
        ],
        "temple_spiritual": [
            "File:Jodhpur - old town, view from Maa Jwalamukhi Devi Temple, 20191209 1628 7706.jpg",
            "File:Jodhpur - old town, view from Maa Jwalamukhi Devi Temple, 20191209 1630 7709.jpg",
            "File:Temples at Mandor (4571805346).jpg",
            "File:Chamunda mata temple atop Mehrangarh fort in Jodhpur, Rajasthan.jpg",
        ],
        "museum": [
            "File:Museum room of Umaid Bhawan Palace (30695049287).jpg",
            "File:20191210 Jaswant Thada, Jodhpur 1242 7961.jpg",
            "File:20191210 Mehrangarh Fort, Jodhpur 1016 7834.jpg",
        ],
        "art_gallery": [
            "File:Museum room of Umaid Bhawan Palace (30695049287).jpg",
            "File:Blue Houses in Jodhpur, Rajasthan.jpg",
        ],
        "park_garden": [
            "File:Mandore Garden in Mandore, Jodhpur city, Rajasthan 02.jpg",
            "File:Mandore Garden in Mandore, Jodhpur city, Rajasthan 04.jpg",
            "File:Kaylana Lake, Jodhpur.jpg",
        ],
        "zoo_wildlife": [
            "File:Kaylana Lake, Jodhpur.jpg",
            "File:Mandore Garden in Mandore, Jodhpur city, Rajasthan 04.jpg",
        ],
        "bazaar_shopping": [
            "File:Jodhpur, India, Jodhpur Clock Tower (Ghanta Ghar).jpg",
            "File:20191210 Ghantaghar Market, Jodhpur 1505 8047.jpg",
            "File:Rajasthan-Jodhpur-Sardar-Market-entrance-Apr-2004-01.JPG",
        ],
        "landmark": [
            "File:Toorji Ka Jhalra.jpg",
            "File:Blue Houses in Jodhpur, Rajasthan.jpg",
            "File:Blue houses in Jodhpur seen from Mehrangarh Fort, India set-473 (5581471860).jpg",
            "File:Toorji Ka Jhalra Toorji's Step Well Jodhpur DSCN0671 (1) 09.jpg",
        ],
        "viewpoint": [
            "File:Blue houses in Jodhpur seen from Mehrangarh Fort, India set-473 (5581471860).jpg",
            "File:20191210 Widok z dachu w Dźodhpurze 1556 8059.jpg",
            "File:20191210 Mehrangarh Fort, Jodhpur 1016 7834.jpg",
        ],
        "heritage_haveli": [
            "File:1996 -218-20A Jodhpur Hotel Umaid Bhawan Palace (2233393509).jpg",
            "File:1996 -214-30A Jodhpur Hotel Umaid Bhawan Palace (2233385431).jpg",
            "File:Courtyard of the Ranthambhore Heritage Haveli Hotel (54364280395).jpg",
        ],
        "luxury_hotel": [
            "File:1996 -218-20A Jodhpur Hotel Umaid Bhawan Palace (2233393509).jpg",
            "File:Umaid Bhawan, Jodhpur.jpg",
            "File:1996 -214-30A Jodhpur Hotel Umaid Bhawan Palace (2233385431).jpg",
        ],
        "mid_hotel": [
            "File:20191210 Widok z dachu w Dźodhpurze 1556 8059.jpg",
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
            "File:Courtyard of Samode Haveli, Jaipur.jpg",
        ],
        "budget_hotel": [
            "File:Blue Houses in Jodhpur, Rajasthan.jpg",
            "File:20191210 Widok z dachu w Dźodhpurze 1556 8059.jpg",
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
        ],
        "guesthouse": [
            "File:Blue Houses in Jodhpur, Rajasthan.jpg",
            "File:20191210 Widok z dachu w Dźodhpurze 1556 8059.jpg",
            "File:Brahmins Houses Jodhpur (1580934351).jpg",
        ],
        "hostel": [
            "File:Zostel Delhi.jpg",
            "File:Blue Houses in Jodhpur, Rajasthan.jpg",
            "File:Hostel Room Inside at UAiU.jpg",
        ],
        "tip": [
            "File:20191210 Mehrangarh Fort, Jodhpur 1016 7834.jpg",
            "File:Toorji Ka Jhalra.jpg",
            "File:20191210 Ghantaghar Market, Jodhpur 1505 8047.jpg",
            "File:Blue Houses in Jodhpur, Rajasthan.jpg",
        ],
    },
    "jaisalmer": {
        "fort_palace": [
            "File:Jaisalmer forteresse.jpg",
            "File:Fort Jaisalmer i panorama miasta.jpg",
            "File:Jaisalmer Fort, India.jpg",
            "File:PATWON KI HAVELI jpg.jpg",
        ],
        "heritage_site": [
            "File:PATWON KI HAVELI jpg.jpg",
            "File:Patwon Ki Haveli - 26140771308.jpg",
            "File:Kuldhara, an abandoned village (30738705327).jpg",
            "File:Resting places.jpg",
        ],
        "monument": [
            "File:Resting places.jpg",
            "File:Bada Bagh 03.jpg",
            "File:Patwon Ki Haveli - 26140771308.jpg",
        ],
        "temple_spiritual": [
            "File:Tanot Mata, Jaisalmer, Rajasthan.jpg",
            "File:Tanot-Mata-Entrance.jpg",
            "File:Main entrance of Gadisar Lake.jpg",
        ],
        "museum": [
            "File:PATWON KI HAVELI jpg.jpg",
            "File:Jaisalmer-Patwon Ki Haveli-21-Kapelle-2018-gje.jpg",
        ],
        "park_garden": [
            "File:Main entrance of Gadisar Lake.jpg",
            "File:Gadisar Lake, Jaisalamer.jpg",
            "File:Gadsisar Lake Sunset.jpg",
        ],
        "bazaar_shopping": [
            "File:Buildings and street market inside the Jaisalmer Fort at Jaisalmer 14.jpg",
            "File:Embroidered and handmade rugs are one of the main handicraft items of Jaisalmer, Rajasthan.jpg",
            "File:Handmade rugs are one of the main handicraft items of Jaisalmer, Rajasthan.jpg",
        ],
        "landmark": [
            "File:Camels at Sam sand dunes, Jaisalmer (44753465845).jpg",
            "File:Sunset Sand Dunes Jaisalmer Dec14 DSC 6540.jpg",
            "File:Thar desert Rajasthan India.jpg",
            "File:Gadsisar Lake Sunset.jpg",
        ],
        "viewpoint": [
            "File:Fort Jaisalmer i panorama miasta.jpg",
            "File:Sunset Sand Dunes Jaisalmer Dec14 DSC 6540.jpg",
            "File:Bada Bagh 03.jpg",
        ],
        "heritage_haveli": [
            "File:PATWON KI HAVELI jpg.jpg",
            "File:Heritage Inn Hotel, Jaisalmer.jpg",
            "File:Jaisalmer-Hotel Desert Tulip-04-2018-gje.jpg",
        ],
        "luxury_hotel": [
            "File:Jaisalmer-Hotel Desert Tulip-04-2018-gje.jpg",
            "File:Jaisalmer-Hotel Desert Tulip-06-2018-gje.jpg",
            "File:Heritage Inn Hotel, Jaisalmer.jpg",
        ],
        "mid_hotel": [
            "File:Hotel Moomal Jaiselmer.jpg",
            "File:Jaisalmer-Hotel Desert Tulip-16-2018-gje.jpg",
            "File:Heritage Inn Hotel, Jaisalmer 2.jpg",
        ],
        "budget_hotel": [
            "File:Hotel Moomal Jaiselmer.jpg",
            "File:Buildings and street market inside the Jaisalmer Fort at Jaisalmer 14.jpg",
            "File:Jaisalmer-Hotel Desert Tulip-16-2018-gje.jpg",
        ],
        "guesthouse": [
            "File:Jaisalmer Fort, India.jpg",
            "File:Hotel Moomal Jaiselmer.jpg",
            "File:Thar desert Rajasthan India.jpg",
        ],
        "hostel": [
            "File:Zostel Delhi.jpg",
            "File:Fort Jaisalmer i panorama miasta.jpg",
            "File:Hostel Room Inside at UAiU.jpg",
        ],
        "tip": [
            "File:Fort Jaisalmer i panorama miasta.jpg",
            "File:Camels at Sam sand dunes, Jaisalmer (44753465845).jpg",
            "File:Gadsisar Lake Sunset.jpg",
            "File:Rajasthani Folk dance.jpg",
        ],
    },
    "pushkar": {
        "temple_spiritual": [
            "File:Brahma Temple, Pushkar, RJ.jpg",
            "File:20191215 Świątynia Savitri w Puszkarze 1016 8669 DxO.jpg",
            "File:20191214 Hanuman Shri rama Vaikunth Nath Swami Temple in Pushkar 1606 8527 DxO.jpg",
        ],
        "bazaar_shopping": [
            "File:Bazaar in the evening, Pushkar Fair 2019 (49147091372).jpg",
            "File:Pushkar Camel Fair (49147147747).jpg",
            "File:Pushkar Camel Fair (49153853733).jpg",
        ],
        "landmark": [
            "File:Evening lights by the Pushkar Lake, Pushkar.jpg",
            "File:20191214 Ghats in Pushkar 1713 8593.jpg",
            "File:20191214 Zachód słońca nad jeziorem Puszkar 1721 8613.jpg",
            "File:Pushkar, India, Pushkar Lake Ghats 2.jpg",
        ],
        "heritage_site": [
            "File:20191214 Ghats in Pushkar 1713 8593.jpg",
            "File:Pushkar, India, Pushkar Lake Ghats 2.jpg",
        ],
        "park_garden": [
            "File:20191214 Zachód słońca nad jeziorem Puszkar 1721 8613.jpg",
            "File:20191215 Kanał zasilający jezioro Puszkar 0926 8634.jpg",
        ],
        "viewpoint": [
            "File:20191215 Widok na Puszkar ze Świątyni Savitri 1047 8676 DxO.jpg",
            "File:Evening lights by the Pushkar Lake, Pushkar.jpg",
        ],
        "heritage_haveli": [
            "File:Courtyard of the Ranthambhore Heritage Haveli Hotel (54364280395).jpg",
            "File:Evening lights by the Pushkar Lake, Pushkar.jpg",
        ],
        "luxury_hotel": [
            "File:Courtyard of the Ranthambhore Heritage Haveli Hotel (54364280395).jpg",
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
        ],
        "mid_hotel": [
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
            "File:20191214 Ghats in Pushkar 1713 8593.jpg",
        ],
        "budget_hotel": [
            "File:20191214 Zachód słońca nad jeziorem Puszkar 1721 8613.jpg",
            "File:Hotel room at GRT Temple Bay Resorts, Mahabalipuram.jpeg",
        ],
        "guesthouse": [
            "File:Evening lights by the Pushkar Lake, Pushkar.jpg",
            "File:20191214 Ghats in Pushkar 1713 8593.jpg",
        ],
        "hostel": [
            "File:Zostel Delhi.jpg",
            "File:Hostel Room Inside at UAiU.jpg",
            "File:20191214 Zachód słońca nad jeziorem Puszkar 1721 8613.jpg",
        ],
        "tip": [
            "File:Evening lights by the Pushkar Lake, Pushkar.jpg",
            "File:Brahma Temple, Pushkar, RJ.jpg",
            "File:Bazaar in the evening, Pushkar Fair 2019 (49147091372).jpg",
        ],
    },
}

# Shared authentic Rajasthani culinary Wikimedia Commons pools applied across cities
_SHARED_FOOD_POOLS: dict[str, list[str]] = {
    "fine_dining": [
        'File:"Delectable Dal Baati Churma".jpg',
        "File:Rajasthani Thali (26444240868).jpg",
        "File:Rajasthani Thali at Rajdhani.jpg",
    ],
    "casual_dining": [
        "File:Rajasthani Thali at Rajdhani.jpg",
        "File:Rajasthani Thali from The Rajdhani Restaurant.jpg",
        'File:"Delectable Dal Baati Churma".jpg',
        "File:Rajasthani Thali (26444240868).jpg",
    ],
    "street_food": [
        "File:Jodhpuri Kanda(Pyaaz) Kachori with tamarind chutney.jpg",
        "File:Mirchi Bada Mirchi bajji.jpg",
        "File:Mirchi Bada from Jodhpur 1.jpg",
        "File:Rajasthani Pyaz ki Kachori.JPG",
    ],
    "sweets_snacks": [
        "File:Ghevar Rabri.jpg",
        "File:Ghevar with Malai Topping.jpg",
        "File:Lassi(sweet).JPG",
        "File:Indian sweets gulab jamun, jalebi, and moong dal halwa on a patterned dessert plate at a banquet in India.jpg",
    ],
    "cafe": [
        "File:Masala Chai.JPG",
        "File:20191205 Sprzedawca masala czaj w Starym Delhi 0604 6737.jpg",
        "File:Masala Tea and South Indian Filter Coffee.jpg",
        "File:Lassi (Sweet).JPG",
    ],
}


def _clean_html(text: str) -> str:
    unescaped = html.unescape(text or "")
    stripped = _TAG_RE.sub("", unescaped)
    return " ".join(stripped.split()).strip()


def _normalize_tokens(text: str) -> list[str]:
    cleaned = _NON_ALNUM_RE.sub(" ", (text or "").lower()).strip()
    return [tok for tok in cleaned.split() if len(tok) >= 3 and tok not in _STOPWORDS]


def _extract_image_record(
    page: dict[str, Any],
    *,
    is_reference: bool = False,
    city_label: str = "",
) -> dict[str, str] | None:
    title = str(page.get("title", "")).strip()
    if not title:
        return None
    title_lower = title.lower()
    if any(bad in title_lower for bad in _BAD_FILENAME_TOKENS):
        return None
    info_list = page.get("imageinfo") or []
    if not info_list:
        return None
    ii = info_list[0]
    mime = str(ii.get("mime", "")).lower()
    if mime and mime not in {"image/jpeg", "image/png", "image/webp"}:
        return None
    width = int(ii.get("width") or 0)
    height = int(ii.get("height") or 0)
    if width < 450 or height < 280:
        return None
    ratio = width / max(height, 1)
    if not (0.85 <= ratio <= 2.5):
        return None

    thumb_url = ii.get("thumburl") or ii.get("url") or ""
    if not thumb_url or not str(thumb_url).startswith("https://"):
        return None

    ext = ii.get("extmetadata", {})
    license_name = _clean_html(ext.get("LicenseShortName", {}).get("value", ""))
    artist = _clean_html(ext.get("Artist", {}).get("value", ""))
    if len(artist) > 60:
        artist = artist[:57].rstrip() + "..."

    prefix = f"Wikimedia Commons ({city_label} Reference)" if is_reference and city_label else "Wikimedia Commons"
    attr_parts = [prefix]
    if artist:
        attr_parts.append(f"Photo: {artist}")
    if license_name:
        attr_parts.append(license_name)

    filename = title[5:] if title.startswith("File:") else title
    return {
        "filename": filename,
        "thumb_url": str(thumb_url),
        "description_url": str(ii.get("descriptionurl", "")),
        "license": license_name or "Verify on Commons",
        "artist": artist,
        "attribution": " · ".join(attr_parts),
    }


def _get_json_retry(
    client: httpx.Client, url: str, params: dict[str, Any], *, max_retries: int = 5
) -> dict[str, Any]:
    """Perform polite Wikimedia GET with Retry-After handling for 429/503 responses."""
    for attempt in range(max_retries):
        resp = client.get(url, params=params)
        if resp.status_code in {429, 500, 502, 503, 504} and attempt < max_retries - 1:
            retry_after = resp.headers.get("Retry-After", "")
            wait_sec = float(retry_after) if retry_after.isdigit() else (2.5 * (attempt + 1))
            time.sleep(min(wait_sec, 15.0))
            continue
        resp.raise_for_status()
        time.sleep(0.08)
        return resp.json()
    return {}


def _fetch_commons_files_batch(
    client: httpx.Client,
    titles: list[str],
    *,
    is_reference: bool = False,
    city_label: str = "",
) -> dict[str, dict[str, str]]:
    """Fetch Wikimedia Commons imageinfo records keyed by normalized File: title."""
    unique = sorted({t if t.startswith("File:") else f"File:{t}" for t in titles if t})
    out: dict[str, dict[str, str]] = {}
    for i in range(0, len(unique), 25):
        batch = unique[i : i + 25]
        data = _get_json_retry(
            client,
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "titles": "|".join(batch),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": "640",
                "format": "json",
            },
        )
        query = data.get("query", {})
        # Map redirects/normalizations back cleanly
        alias_map: dict[str, str] = {}
        for item in query.get("normalized", []) + query.get("redirects", []):
            alias_map[item["to"]] = item["from"]
        for page in query.get("pages", {}).values():
            rec = _extract_image_record(page, is_reference=is_reference, city_label=city_label)
            if rec:
                page_title = page.get("title", "")
                out[page_title] = rec
                if page_title in alias_map:
                    out[alias_map[page_title]] = rec
    return out


def fetch_media_for_wikidata_ids(wikidata_ids: list[str]) -> dict[str, dict[str, str]]:
    """Fetch Wikimedia Commons thumbnail URLs & attributions keyed by Wikidata Q-ID."""
    if not wikidata_ids:
        return {}

    unique_ids = sorted(set(wikidata_ids))
    headers = {"User-Agent": USER_AGENT}
    qid_to_file: dict[str, str] = {}

    with httpx.Client(timeout=25.0, headers=headers) as client:
        for i in range(0, len(unique_ids), 40):
            batch = unique_ids[i : i + 40]
            wb_json = _get_json_retry(
                client,
                "https://www.wikidata.org/w/api.php",
                {
                    "action": "wbgetentities",
                    "ids": "|".join(batch),
                    "props": "claims",
                    "format": "json",
                },
            )
            entities = wb_json.get("entities", {})
            for qid, ent in entities.items():
                p18 = ent.get("claims", {}).get("P18", [])
                if p18:
                    filename = (
                        p18[0]
                        .get("mainsnak", {})
                        .get("datavalue", {})
                        .get("value", "")
                    )
                    if isinstance(filename, str) and filename.strip():
                        qid_to_file[qid] = filename.strip()

        results: dict[str, dict[str, str]] = {}
        for qid, filename in sorted(qid_to_file.items()):
            title = filename if filename.startswith("File:") else f"File:{filename}"
            c_json = _get_json_retry(
                client,
                "https://commons.wikimedia.org/w/api.php",
                {
                    "action": "query",
                    "titles": title,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata",
                    "iiurlwidth": "640",
                    "format": "json",
                },
            )
            pages = c_json.get("query", {}).get("pages", {})
            if not pages:
                continue
            page = next(iter(pages.values()))
            info_list = page.get("imageinfo", [])
            if not info_list:
                continue
            ii = info_list[0]
            thumb_url = ii.get("thumburl") or ii.get("url") or ""
            if not thumb_url:
                continue

            ext = ii.get("extmetadata", {})
            license_name = _clean_html(ext.get("LicenseShortName", {}).get("value", ""))
            artist = _clean_html(ext.get("Artist", {}).get("value", ""))
            if len(artist) > 60:
                artist = artist[:57].rstrip() + "..."

            attr_parts = ["Wikimedia Commons"]
            if artist:
                attr_parts.append(f"Photo: {artist}")
            if license_name:
                attr_parts.append(license_name)

            results[qid] = {
                "filename": filename,
                "thumb_url": thumb_url,
                "description_url": ii.get("descriptionurl", ""),
                "license": license_name or "Verify on Commons",
                "artist": artist,
                "attribution": " · ".join(attr_parts),
            }
    return results


def _prewarm_wiki_hints(
    client: httpx.Client, city_id: str
) -> dict[str, dict[str, str]]:
    """Batch-resolve Wikipedia P18 images for landmark hints in 1-2 requests."""
    wiki_titles = sorted(
        {
            val
            for k, (kind, val) in _EXACT_PLACE_HINTS.items()
            if k.startswith(f"{city_id}:") and kind == "wikipedia"
        }
    )
    if not wiki_titles:
        return {}
    out: dict[str, dict[str, str]] = {}
    for i in range(0, len(wiki_titles), 25):
        batch = wiki_titles[i : i + 25]
        data = _get_json_retry(
            client,
            "https://en.wikipedia.org/w/api.php",
            {
                "action": "query",
                "titles": "|".join(batch),
                "prop": "pageimages",
                "piprop": "name",
                "format": "json",
            },
        )
        title_to_img: dict[str, str] = {}
        alias_map: dict[str, str] = {}
        for item in data.get("query", {}).get("normalized", []) + data.get("query", {}).get("redirects", []):
            alias_map[item["to"]] = item["from"]
        for p in data.get("query", {}).get("pages", {}).values():
            img_name = p.get("pageimage")
            if img_name:
                ftitle = f"File:{img_name.replace('_', ' ')}"
                ptitle = p.get("title", "")
                title_to_img[ptitle] = ftitle
                if ptitle in alias_map:
                    title_to_img[alias_map[ptitle]] = ftitle
        if title_to_img:
            fetched = _fetch_commons_files_batch(client, list(title_to_img.values()))
            for wtitle, ftitle in title_to_img.items():
                if ftitle in fetched:
                    out[wtitle] = fetched[ftitle]
    return out


def _search_wikipedia_or_commons(
    client: httpx.Client,
    place: Place,
    city_label: str,
    hint_cache: dict[str, dict[str, str]],
) -> dict[str, str] | None:
    """Resolve an individual Wikimedia Commons image only on strong place-name match."""
    norm_name = " ".join(_NON_ALNUM_RE.sub(" ", place.name.lower()).split())
    for hint_key, (_kind, value) in _EXACT_PLACE_HINTS.items():
        h_city, h_sub = hint_key.split(":", 1)
        if h_city == place.city and h_sub in norm_name:
            if value in hint_cache:
                return hint_cache[value]

    tokens = _normalize_tokens(place.name)
    if not tokens:
        return None

    try:
        # 1) Try Wikipedia search first for notable heritage/attractions
        if place.category == PlaceCategory.ATTRACTION or place.subcategory in {"heritage_haveli", "luxury_hotel"}:
            w_json = _get_json_retry(
                client,
                "https://en.wikipedia.org/w/api.php",
                {
                    "action": "query",
                    "list": "search",
                    "srsearch": f"{place.name} {city_label}",
                    "srlimit": "2",
                    "format": "json",
                },
            )
            for hit in w_json.get("query", {}).get("search", []):
                htitle = hit.get("title", "")
                htokens = set(_NON_ALNUM_RE.sub(" ", htitle.lower()).split())
                overlap = sum(1 for t in tokens if t in htokens)
                snippet_lower = _clean_html(hit.get("snippet", "")).lower()
                if overlap >= min(2, len(tokens)) and (
                    city_label.lower() in snippet_lower
                    or "rajasthan" in snippet_lower
                    or city_label.lower() in htitle.lower()
                ):
                    p_json = _get_json_retry(
                        client,
                        "https://en.wikipedia.org/w/api.php",
                        {
                            "action": "query",
                            "titles": htitle,
                            "prop": "pageimages",
                            "piprop": "name",
                            "format": "json",
                        },
                    )
                    for p in p_json.get("query", {}).get("pages", {}).values():
                        img_name = p.get("pageimage")
                        if img_name:
                            fetched = _fetch_commons_files_batch(client, [f"File:{img_name.replace('_', ' ')}"])
                            rec = next(iter(fetched.values()), None)
                            if rec:
                                return rec

        # 2) Strict Wikimedia Commons filename search (must share non-generic token + city)
        clean_query = f'"{place.name}" {city_label} filetype:bitmap'
        c_json = _get_json_retry(
            client,
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "generator": "search",
                "gsrnamespace": "6",
                "gsrsearch": clean_query,
                "gsrlimit": "3",
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": "640",
                "format": "json",
            },
        )
        for page in c_json.get("query", {}).get("pages", {}).values():
            ftitle_lower = str(page.get("title", "")).lower()
            if city_label.lower() not in ftitle_lower and not any(t in ftitle_lower for t in tokens if len(t) >= 4):
                continue
            if any(t in ftitle_lower for t in tokens):
                rec = _extract_image_record(page)
                if rec:
                    return rec
    except Exception:
        return None
    return None


def _build_city_pools(city_id: str, city_label: str) -> dict[str, list[dict[str, str]]]:
    """Resolve verified landscape Wikimedia Commons pools per subcategory for one city."""
    city_spec = dict(_CURATED_CITY_POOLS.get(city_id, {}))
    for food_sub, files in _SHARED_FOOD_POOLS.items():
        city_spec.setdefault(food_sub, files)

    all_titles = [fn for flist in city_spec.values() for fn in flist]
    with httpx.Client(timeout=25.0, headers={"User-Agent": USER_AGENT}) as client:
        resolved = _fetch_commons_files_batch(
            client, all_titles, is_reference=True, city_label=city_label
        )

    pools: dict[str, list[dict[str, str]]] = {}
    for subcat, flist in city_spec.items():
        items = [resolved[fn] for fn in flist if fn in resolved]
        if items:
            pools[subcat] = items

    # Ensure top-level category fallbacks exist in pools
    if "attraction" not in pools:
        attr_pool = pools.get("fort_palace") or pools.get("landmark") or pools.get("temple_spiritual") or []
        if attr_pool:
            pools["attraction"] = attr_pool
    if "stay" not in pools:
        stay_pool = pools.get("mid_hotel") or pools.get("heritage_haveli") or pools.get("budget_hotel") or []
        if stay_pool:
            pools["stay"] = stay_pool
    if "food" not in pools:
        food_pool = pools.get("casual_dining") or pools.get("street_food") or []
        if food_pool:
            pools["food"] = food_pool
    return pools


def _apply_media_to_csv(
    csv_path: Path,
    city_id: str,
    by_wikidata: dict[str, dict[str, str]],
    by_place_id: dict[str, dict[str, str]],
    by_subcategory: dict[str, list[dict[str, str]]],
) -> tuple[int, int]:
    """Update ONLY wikimedia_commons & image_attribution in places.csv; preserve all else."""
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or PLACE_CSV_COLUMNS

    updated = 0
    total = len(rows)
    for row in rows:
        pid = row["place_id"]
        qid = row.get("wikidata_id", "")
        media: dict[str, str] | None = None

        if pid in by_place_id:
            media = by_place_id[pid]
        elif qid and qid in by_wikidata:
            media = by_wikidata[qid]
        elif row.get("wikimedia_commons", "").startswith("https://"):
            continue
        else:
            subcat = row.get("subcategory", "")
            cat = row.get("category", "")
            pool = by_subcategory.get(subcat) or by_subcategory.get(cat) or by_subcategory.get("tip") or []
            if pool:
                idx = sum((i + 1) * ord(ch) for i, ch in enumerate(pid)) % len(pool)
                media = pool[idx]

        if media and media.get("thumb_url"):
            new_url = media["thumb_url"]
            new_attr = media.get("attribution", "Wikimedia Commons")
            if row.get("wikimedia_commons") != new_url or row.get("image_attribution") != new_attr:
                row["wikimedia_commons"] = new_url
                row["image_attribution"] = new_attr
                updated += 1

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    return total, updated


def process_city(city_id: str, *, apply_csv: bool = False, refresh: bool = False) -> None:
    cfg = load_city_config(city_id, repo_root=REPO_ROOT)
    if not cfg.curated_media_json:
        print(f"ERROR: city manifest {city_id} missing curated_media_json path.")
        return

    out_path = cfg.resolve_path(cfg.curated_media_json, repo_root=REPO_ROOT)
    existing: dict[str, Any] = {}
    if out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    places = load_places(city_id, repo_root=REPO_ROOT)
    qids = [p.wikidata_id for p in places if p.wikidata_id]

    existing_wikidata = existing.get("by_wikidata_id", {}) if not refresh else {}
    missing_qids = [q for q in qids if q not in existing_wikidata]
    fetched_wikidata = fetch_media_for_wikidata_ids(missing_qids) if missing_qids else {}
    by_wikidata = {**existing_wikidata, **fetched_wikidata}

    # Resolve verified Wikimedia Commons pools for all subcategories
    by_subcategory = _build_city_pools(city_id, cfg.display_name)

    # Pre-warm curated exact Commons & Wikipedia landmark hints in 1-2 batched calls
    hint_files = [val for k, (kind, val) in _EXACT_PLACE_HINTS.items() if k.startswith(f"{city_id}:") and kind == "commons_file"]
    with httpx.Client(timeout=25.0, headers={"User-Agent": USER_AGENT}) as client:
        commons_cache = _fetch_commons_files_batch(client, hint_files)
        wiki_cache = _prewarm_wiki_hints(client, city_id)
        hint_cache = {**commons_cache, **wiki_cache}

        existing_by_place = existing.get("by_place_id", {}) if not refresh else {}
        by_place_id: dict[str, dict[str, str]] = dict(existing_by_place)

        # Resolve instant hint matches first (0 extra API calls), then query only major notable places
        search_targets: list[Place] = []
        for p in places:
            if p.place_id in by_place_id:
                continue
            if p.wikidata_id and p.wikidata_id in by_wikidata:
                continue
            norm_name = " ".join(_NON_ALNUM_RE.sub(" ", p.name.lower()).split())
            matched_hint = None
            for hint_key, (_kind, value) in _EXACT_PLACE_HINTS.items():
                h_city, h_sub = hint_key.split(":", 1)
                if h_city == p.city and h_sub in norm_name and value in hint_cache:
                    matched_hint = hint_cache[value]
                    break
            if matched_hint:
                by_place_id[p.place_id] = matched_hint
                continue
            if (
                p.is_must_see
                or p.category == PlaceCategory.TIP
                or p.subcategory in {"fort_palace", "museum", "heritage_site", "heritage_haveli", "luxury_hotel"}
                or (p.category == PlaceCategory.ATTRACTION and p.popularity_rank_score >= 60)
            ):
                search_targets.append(p)

        print(f"[{city_id}] Places={len(places)}, QIDs={len(qids)}, Exact search targets={len(search_targets)}...")
        for p in search_targets:
            rec = _search_wikipedia_or_commons(client, p, cfg.display_name, hint_cache)
            if rec:
                by_place_id[p.place_id] = rec
    time.sleep(1.0)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "city_id": cfg.city_id,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "wikidata:P18 + wikipedia + commons.wikimedia.org",
        "by_wikidata_id": by_wikidata,
        "by_place_id": dict(sorted(by_place_id.items())),
        "by_subcategory": by_subcategory,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[{city_id}] Saved manifest -> {out_path.name} "
        f"(wikidata={len(by_wikidata)}, exact_places={len(by_place_id)}, pools={len(by_subcategory)})"
    )

    if apply_csv:
        csv_path = cfg.resolve_path(cfg.places_csv, repo_root=REPO_ROOT)
        total, updated = _apply_media_to_csv(csv_path, city_id, by_wikidata, by_place_id, by_subcategory)
        print(f"[{city_id}] Applied CSV photos -> {csv_path.name} ({updated}/{total} rows updated)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch license-safe Wikimedia Commons thumbnails.")
    parser.add_argument("--city", default="jaipur", help="City ID under data/cities/<city>.json or 'all'")
    parser.add_argument("--apply", action="store_true", help="Write wikimedia_commons & image_attribution to city CSVs")
    parser.add_argument("--refresh", action="store_true", help="Re-fetch cached entries from APIs")
    args = parser.parse_args()

    cities = list_city_ids(repo_root=REPO_ROOT) if args.city == "all" else [args.city]
    for cid in cities:
        process_city(cid, apply_csv=args.apply, refresh=args.refresh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
