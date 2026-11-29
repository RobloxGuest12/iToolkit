"""Static Apple device model database for iToolkit.

A single, dependency-free, import-side-effect-free table of Apple mobile
devices (iPhone / iPad / iPod touch) keyed by product type identifier
(e.g. "iPhone9,1", "iPad14,8", "iPod9,1").

Public API
----------
    DeviceModel          frozen dataclass describing one model
    MODELS               dict[str, DeviceModel]  product_type -> model
    CHIP_CPIDS           dict[str, int]          chip short name -> CPID (hex int)
    lookup(product_type) -> DeviceModel | None
    name_for(product_type) -> str | None
    parse_version("17.4.1") -> (17, 4)
    cpid_to_chip(0x8015)    -> "A11"
    is_checkm8(0x8015)      -> True

Field semantics / conventions
------------------------------
*   arch          "arm64" for A7 and later (A7+ are 64-bit capable; Apple's
                  A12+/A17 Pro+ use the arm64e ABI, but this database keeps
                  the two-value convention requested by the API: arm64),
                  "armv7" for A6 and earlier (S5L8900/S5L8720/S5L8920/
                  S5L8922/S5L8930(A4)/A5/A5X/A6/A6X).
*   checkm8       True ONLY for A7, A8, A8X, A9, A9X, A10 Fusion, A10X, A11.
                  A6 and earlier bootroms are a different generation of bootrom
                  (not checkm8); A12+ are not vulnerable.
*   generation    "legacy"   : pre-A9 hardware (S5L* / A4..A8X) -- i.e. the
                                "iOS <= 12 era" devices (see note below),
                                "classic"  : A9 / A9X / A10 Fusion / A10X / A11,
                                "modern"   : A12 and later A-series (A12..A20 Pro),
                                "silicon"  : M-series iPads (M1..M5).
                  NOTE: iPad Air 2 / iPad mini 4 (A8/A8X) last ran iPadOS 15
                  rather than iOS 12; they are classified "legacy" because the
                  chip rule (pre-A9) wins over the ios_max<=12 rule.
*   ios_min       the first major/minor OS the device shipped with / supports.
*   ios_max       the last OFFICIAL iOS/iPadOS release line for the hardware.
                  MAJORS ARE AUTHORITATIVE -- minors are best effort (e.g.
                  iPhone 6s really ends at 15.8.x, so (15, 8); iOS 16 devices
                  end at 16.7.x, so (16, 7)).  Comparisons should normally use
                  ios_max[0] only.
                  For devices still being updated, ios_max is the CURRENT
                  major, (27, 0) as of November 2026 (iOS/iPadOS 27).  These
                  rows must be revisited when Apple ships the next major.

Sources (consulted 2026-11): Apple support compatibility pages, Apple Wiki /
The iPhone Wiki (CHIP tag table), the adamawolf "Apple mobile device types"
gist, appledb.dev, everymac/everyipad, ipsw.me, libirecovery device table,
Wikipedia iOS/iPadOS version-history device tables.

Known uncertainties / deliberate omissions
-------------------------------------------
*   "A6" CPID: the project brief cited 0x8955 as "confirmed", but every
    primary source (Apple Wiki CHIP table S5L8950 (A6): 0x8950 /
    S5L8955 (A6X): 0x8955, libirecovery's irecv_devices table, ipsw.me
    platform s5l8950x) says the iPhone 5/5c A6 is 0x8950 and 0x8955 is the
    iPad 4's A6X.  CHIP_CPIDS therefore maps "A6" -> 0x8950 and
    "A6X" -> 0x8955.  Flip the value if the brief's number is preferred.
*   iPhone11,1 / iPhone11,3 / iPhone11,5 appear in some community tables but
    no released iPhone uses them (XS = iPhone11,2; XS Max = iPhone11,4/11,6;
    XR = iPhone11,8) -- omitted.
*   iPhone19,1 / iPhone19,5 / iPhone19,6 were seen on Apple's backend before
    the September 2026 event; they are believed to be the still-unannounced
    iPhone 18 / iPhone Air 2 / iPhone 18e.  Mapping unconfirmed -> omitted.
    (Included from the 2026 line: iPhone19,2/19,3/19,7 = iPhone 18 Pro /
    iPhone 18 Pro Max, and iPhone19,4 = "iPhone Duo" per AppleDB + Apple's
    own iOS 27 compatibility page.)
*   iPad18,* and iPad19,3..iPad19,6 are future/unannounced identifiers only.
*   A5 has several CPIDs (0x8940 iPhone 4S, 0x8942 iPad 2 / iPad mini,
    0x8947 A5 rev B); CHIP_CPIDS stores the iPhone 4S value and the variants
    are additionally recognised via _CPID_VARIANTS.
*   A9 has two fabs (0x8000 Samsung, 0x8003 TSMC) -- both mapped to "A9".
*   A12X and A12Z share CPID 0x8027 (reported as "A12X" by cpid_to_chip);
    A18/A18 Pro share 0x8140; A19/A19 Pro share 0x8150.
*   M-series and A20 Pro CPIDs were not verified and are intentionally left
    out of CHIP_CPIDS.
"""

from dataclasses import dataclass

__all__ = [
    "DeviceModel",
    "MODELS",
    "CHIP_CPIDS",
    "lookup",
    "name_for",
    "parse_version",
    "cpid_to_chip",
    "is_checkm8",
]


@dataclass(frozen=True)
class DeviceModel:
    product_type: str      # e.g. "iPhone9,1"
    name: str              # marketing name, e.g. "iPhone 7"
    chip: str              # e.g. "A10 Fusion"
    arch: str              # "arm64" (A7 and later) or "armv7" (A6 and earlier)
    checkm8: bool          # True if vulnerable to checkm8 (A7..A11 inclusive)
    ios_min: tuple[int, int]   # (major, minor) earliest supported version
    ios_max: tuple[int, int]   # (major, minor) last official release (major authoritative)
    generation: str        # "legacy" | "classic" | "modern" | "silicon"


# ---------------------------------------------------------------------------
# Raw table: (product_type, name, chip, arch, checkm8, ios_min, ios_max, generation)
# ---------------------------------------------------------------------------

_ROWS = (
    # ------------------------------- iPhone -------------------------------
    ("iPhone1,1", "iPhone", "Samsung S5L8900", "armv7", False, (1, 0), (3, 1), "legacy"),
    ("iPhone1,2", "iPhone 3G", "Samsung S5L8900", "armv7", False, (2, 0), (4, 2), "legacy"),
    ("iPhone2,1", "iPhone 3GS", "Samsung S5L8920", "armv7", False, (3, 0), (6, 1), "legacy"),
    ("iPhone3,1", "iPhone 4 (GSM)", "A4", "armv7", False, (4, 0), (7, 1), "legacy"),
    ("iPhone3,2", "iPhone 4 (GSM Rev A)", "A4", "armv7", False, (4, 0), (7, 1), "legacy"),
    ("iPhone3,3", "iPhone 4 (CDMA)", "A4", "armv7", False, (4, 0), (7, 1), "legacy"),
    ("iPhone4,1", "iPhone 4S", "A5", "armv7", False, (5, 0), (9, 3), "legacy"),
    ("iPhone5,1", "iPhone 5 (GSM)", "A6", "armv7", False, (6, 0), (10, 3), "legacy"),
    ("iPhone5,2", "iPhone 5 (Global)", "A6", "armv7", False, (6, 0), (10, 3), "legacy"),
    ("iPhone5,3", "iPhone 5c (GSM)", "A6", "armv7", False, (7, 0), (10, 3), "legacy"),
    ("iPhone5,4", "iPhone 5c (Global)", "A6", "armv7", False, (7, 0), (10, 3), "legacy"),
    ("iPhone6,1", "iPhone 5s (GSM)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPhone6,2", "iPhone 5s (Global)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPhone7,1", "iPhone 6 Plus", "A8", "arm64", True, (8, 0), (12, 5), "legacy"),
    ("iPhone7,2", "iPhone 6", "A8", "arm64", True, (8, 0), (12, 5), "legacy"),
    ("iPhone8,1", "iPhone 6s", "A9", "arm64", True, (9, 0), (15, 8), "classic"),
    ("iPhone8,2", "iPhone 6s Plus", "A9", "arm64", True, (9, 0), (15, 8), "classic"),
    ("iPhone8,4", "iPhone SE (1st generation)", "A9", "arm64", True, (9, 0), (15, 8), "classic"),
    ("iPhone9,1", "iPhone 7 (Global)", "A10 Fusion", "arm64", True, (10, 0), (15, 8), "classic"),
    ("iPhone9,2", "iPhone 7 Plus (Global)", "A10 Fusion", "arm64", True, (10, 0), (15, 8), "classic"),
    ("iPhone9,3", "iPhone 7 (GSM)", "A10 Fusion", "arm64", True, (10, 0), (15, 8), "classic"),
    ("iPhone9,4", "iPhone 7 Plus (GSM)", "A10 Fusion", "arm64", True, (10, 0), (15, 8), "classic"),
    ("iPhone10,1", "iPhone 8 (Global)", "A11", "arm64", True, (11, 0), (16, 7), "classic"),
    ("iPhone10,2", "iPhone 8 Plus (Global)", "A11", "arm64", True, (11, 0), (16, 7), "classic"),
    ("iPhone10,3", "iPhone X (Global)", "A11", "arm64", True, (11, 0), (16, 7), "classic"),
    ("iPhone10,4", "iPhone 8 (GSM)", "A11", "arm64", True, (11, 0), (16, 7), "classic"),
    ("iPhone10,5", "iPhone 8 Plus (GSM)", "A11", "arm64", True, (11, 0), (16, 7), "classic"),
    ("iPhone10,6", "iPhone X (GSM)", "A11", "arm64", True, (11, 0), (16, 7), "classic"),
    ("iPhone11,2", "iPhone XS", "A12", "arm64", False, (12, 0), (18, 7), "modern"),
    ("iPhone11,4", "iPhone XS Max", "A12", "arm64", False, (12, 0), (18, 7), "modern"),
    ("iPhone11,6", "iPhone XS Max", "A12", "arm64", False, (12, 0), (18, 7), "modern"),
    ("iPhone11,8", "iPhone XR", "A12", "arm64", False, (12, 0), (18, 7), "modern"),
    ("iPhone12,1", "iPhone 11", "A13", "arm64", False, (13, 0), (27, 0), "modern"),
    ("iPhone12,3", "iPhone 11 Pro", "A13", "arm64", False, (13, 0), (27, 0), "modern"),
    ("iPhone12,5", "iPhone 11 Pro Max", "A13", "arm64", False, (13, 0), (27, 0), "modern"),
    ("iPhone12,8", "iPhone SE (2nd generation)", "A13", "arm64", False, (13, 0), (27, 0), "modern"),
    ("iPhone13,1", "iPhone 12 mini", "A14", "arm64", False, (14, 0), (27, 0), "modern"),
    ("iPhone13,2", "iPhone 12", "A14", "arm64", False, (14, 0), (27, 0), "modern"),
    ("iPhone13,3", "iPhone 12 Pro", "A14", "arm64", False, (14, 0), (27, 0), "modern"),
    ("iPhone13,4", "iPhone 12 Pro Max", "A14", "arm64", False, (14, 0), (27, 0), "modern"),
    ("iPhone14,2", "iPhone 13 Pro", "A15", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPhone14,3", "iPhone 13 Pro Max", "A15", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPhone14,4", "iPhone 13 mini", "A15", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPhone14,5", "iPhone 13", "A15", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPhone14,6", "iPhone SE (3rd generation)", "A15", "arm64", False, (15, 4), (27, 0), "modern"),
    ("iPhone14,7", "iPhone 14", "A15", "arm64", False, (16, 0), (27, 0), "modern"),
    ("iPhone14,8", "iPhone 14 Plus", "A15", "arm64", False, (16, 0), (27, 0), "modern"),
    ("iPhone15,2", "iPhone 14 Pro", "A16", "arm64", False, (16, 0), (27, 0), "modern"),
    ("iPhone15,3", "iPhone 14 Pro Max", "A16", "arm64", False, (16, 0), (27, 0), "modern"),
    ("iPhone15,4", "iPhone 15", "A16", "arm64", False, (17, 0), (27, 0), "modern"),
    ("iPhone15,5", "iPhone 15 Plus", "A16", "arm64", False, (17, 0), (27, 0), "modern"),
    ("iPhone16,1", "iPhone 15 Pro", "A17 Pro", "arm64", False, (17, 0), (27, 0), "modern"),
    ("iPhone16,2", "iPhone 15 Pro Max", "A17 Pro", "arm64", False, (17, 0), (27, 0), "modern"),
    ("iPhone17,1", "iPhone 16 Pro", "A18 Pro", "arm64", False, (18, 0), (27, 0), "modern"),
    ("iPhone17,2", "iPhone 16 Pro Max", "A18 Pro", "arm64", False, (18, 0), (27, 0), "modern"),
    ("iPhone17,3", "iPhone 16", "A18", "arm64", False, (18, 0), (27, 0), "modern"),
    ("iPhone17,4", "iPhone 16 Plus", "A18", "arm64", False, (18, 0), (27, 0), "modern"),
    ("iPhone17,5", "iPhone 16e", "A18", "arm64", False, (18, 3), (27, 0), "modern"),
    # iPhone 17 series / iPhone Air (Sept 2025, A19 / A19 Pro)
    ("iPhone18,1", "iPhone 17 Pro", "A19 Pro", "arm64", False, (26, 0), (27, 0), "modern"),
    ("iPhone18,2", "iPhone 17 Pro Max", "A19 Pro", "arm64", False, (26, 0), (27, 0), "modern"),
    ("iPhone18,3", "iPhone 17", "A19", "arm64", False, (26, 0), (27, 0), "modern"),
    ("iPhone18,4", "iPhone Air", "A19 Pro", "arm64", False, (26, 0), (27, 0), "modern"),
    ("iPhone18,5", "iPhone 17e", "A19", "arm64", False, (26, 0), (27, 0), "modern"),
    # iPhone 18 series / iPhone Duo (Sept-Oct 2026, A20 Pro)
    # iPhone19,1 / iPhone19,5 / iPhone19,6 are believed to be the unannounced
    # iPhone 18 / Air 2 / 18e -- omitted, mapping unconfirmed.
    ("iPhone19,2", "iPhone 18 Pro", "A20 Pro", "arm64", False, (27, 0), (27, 0), "modern"),
    ("iPhone19,3", "iPhone 18 Pro Max", "A20 Pro", "arm64", False, (27, 0), (27, 0), "modern"),
    ("iPhone19,7", "iPhone 18 Pro Max", "A20 Pro", "arm64", False, (27, 0), (27, 0), "modern"),
    ("iPhone19,4", "iPhone Duo", "A20 Pro", "arm64", False, (27, 0), (27, 0), "modern"),

    # -------------------------------- iPad --------------------------------
    ("iPad1,1", "iPad (1st generation, Wi-Fi)", "A4", "armv7", False, (3, 2), (5, 1), "legacy"),
    ("iPad1,2", "iPad (1st generation, 3G)", "A4", "armv7", False, (3, 2), (5, 1), "legacy"),
    ("iPad2,1", "iPad 2 (Wi-Fi)", "A5", "armv7", False, (4, 3), (9, 3), "legacy"),
    ("iPad2,2", "iPad 2 (GSM)", "A5", "armv7", False, (4, 3), (9, 3), "legacy"),
    ("iPad2,3", "iPad 2 (CDMA)", "A5", "armv7", False, (4, 3), (9, 3), "legacy"),
    ("iPad2,4", "iPad 2 (Wi-Fi, rev A)", "A5", "armv7", False, (4, 3), (9, 3), "legacy"),
    ("iPad2,5", "iPad mini (1st generation, Wi-Fi)", "A5", "armv7", False, (6, 0), (9, 3), "legacy"),
    ("iPad2,6", "iPad mini (1st generation, Cellular)", "A5", "armv7", False, (6, 0), (9, 3), "legacy"),
    ("iPad2,7", "iPad mini (1st generation, Global)", "A5", "armv7", False, (6, 0), (9, 3), "legacy"),
    ("iPad3,1", "iPad (3rd generation, Wi-Fi)", "A5X", "armv7", False, (5, 1), (9, 3), "legacy"),
    ("iPad3,2", "iPad (3rd generation, CDMA)", "A5X", "armv7", False, (5, 1), (9, 3), "legacy"),
    ("iPad3,3", "iPad (3rd generation, GSM)", "A5X", "armv7", False, (5, 1), (9, 3), "legacy"),
    ("iPad3,4", "iPad (4th generation, Wi-Fi)", "A6X", "armv7", False, (6, 0), (10, 3), "legacy"),
    ("iPad3,5", "iPad (4th generation, GSM)", "A6X", "armv7", False, (6, 0), (10, 3), "legacy"),
    ("iPad3,6", "iPad (4th generation, Global)", "A6X", "armv7", False, (6, 0), (10, 3), "legacy"),
    ("iPad4,1", "iPad Air (Wi-Fi)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPad4,2", "iPad Air (Cellular)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPad4,3", "iPad Air (China)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPad4,4", "iPad mini 2 (Wi-Fi)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPad4,5", "iPad mini 2 (Cellular)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPad4,6", "iPad mini 2 (China)", "A7", "arm64", True, (7, 0), (12, 5), "legacy"),
    ("iPad4,7", "iPad mini 3 (Wi-Fi)", "A7", "arm64", True, (8, 0), (12, 5), "legacy"),
    ("iPad4,8", "iPad mini 3 (Cellular)", "A7", "arm64", True, (8, 0), (12, 5), "legacy"),
    ("iPad4,9", "iPad mini 3 (China)", "A7", "arm64", True, (8, 0), (12, 5), "legacy"),
    ("iPad5,1", "iPad mini 4 (Wi-Fi)", "A8", "arm64", True, (9, 0), (15, 8), "legacy"),
    ("iPad5,2", "iPad mini 4 (Cellular)", "A8", "arm64", True, (9, 0), (15, 8), "legacy"),
    ("iPad5,3", "iPad Air 2 (Wi-Fi)", "A8X", "arm64", True, (8, 1), (15, 8), "legacy"),
    ("iPad5,4", "iPad Air 2 (Cellular)", "A8X", "arm64", True, (8, 1), (15, 8), "legacy"),
    ("iPad6,3", "iPad Pro 9.7-inch (Wi-Fi)", "A9X", "arm64", True, (9, 3), (16, 7), "classic"),
    ("iPad6,4", "iPad Pro 9.7-inch (Cellular)", "A9X", "arm64", True, (9, 3), (16, 7), "classic"),
    ("iPad6,7", "iPad Pro 12.9-inch (1st gen, Wi-Fi)", "A9X", "arm64", True, (9, 1), (16, 7), "classic"),
    ("iPad6,8", "iPad Pro 12.9-inch (1st gen, Cellular)", "A9X", "arm64", True, (9, 1), (16, 7), "classic"),
    ("iPad6,11", "iPad (5th generation, Wi-Fi)", "A9", "arm64", True, (10, 3), (16, 7), "classic"),
    ("iPad6,12", "iPad (5th generation, Cellular)", "A9", "arm64", True, (10, 3), (16, 7), "classic"),
    ("iPad7,1", "iPad Pro 12.9-inch (2nd gen, Wi-Fi)", "A10X", "arm64", True, (10, 3), (17, 7), "classic"),
    ("iPad7,2", "iPad Pro 12.9-inch (2nd gen, Cellular)", "A10X", "arm64", True, (10, 3), (17, 7), "classic"),
    ("iPad7,3", "iPad Pro 10.5-inch (Wi-Fi)", "A10X", "arm64", True, (10, 3), (17, 7), "classic"),
    ("iPad7,4", "iPad Pro 10.5-inch (Cellular)", "A10X", "arm64", True, (10, 3), (17, 7), "classic"),
    ("iPad7,5", "iPad (6th generation, Wi-Fi)", "A10 Fusion", "arm64", True, (11, 3), (17, 7), "classic"),
    ("iPad7,6", "iPad (6th generation, Cellular)", "A10 Fusion", "arm64", True, (11, 3), (17, 7), "classic"),
    ("iPad7,11", "iPad (7th generation, Wi-Fi)", "A10 Fusion", "arm64", True, (13, 1), (18, 7), "classic"),
    ("iPad7,12", "iPad (7th generation, Cellular)", "A10 Fusion", "arm64", True, (13, 1), (18, 7), "classic"),
    ("iPad8,1", "iPad Pro 11-inch (1st gen, Wi-Fi)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,2", "iPad Pro 11-inch (1st gen, 1TB, Wi-Fi)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,3", "iPad Pro 11-inch (1st gen, Cellular)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,4", "iPad Pro 11-inch (1st gen, 1TB, Cellular)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,5", "iPad Pro 12.9-inch (3rd gen, Wi-Fi)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,6", "iPad Pro 12.9-inch (3rd gen, 1TB, Wi-Fi)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,7", "iPad Pro 12.9-inch (3rd gen, Cellular)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,8", "iPad Pro 12.9-inch (3rd gen, 1TB, Cellular)", "A12X", "arm64", False, (12, 0), (26, 7), "modern"),
    ("iPad8,9", "iPad Pro 11-inch (2nd gen, Wi-Fi)", "A12Z", "arm64", False, (13, 4), (27, 0), "modern"),
    ("iPad8,10", "iPad Pro 11-inch (2nd gen, Cellular)", "A12Z", "arm64", False, (13, 4), (27, 0), "modern"),
    ("iPad8,11", "iPad Pro 12.9-inch (4th gen, Wi-Fi)", "A12Z", "arm64", False, (13, 4), (27, 0), "modern"),
    ("iPad8,12", "iPad Pro 12.9-inch (4th gen, Cellular)", "A12Z", "arm64", False, (13, 4), (27, 0), "modern"),
    ("iPad11,1", "iPad mini (5th generation, Wi-Fi)", "A12", "arm64", False, (12, 2), (26, 7), "modern"),
    ("iPad11,2", "iPad mini (5th generation, Cellular)", "A12", "arm64", False, (12, 2), (26, 7), "modern"),
    ("iPad11,3", "iPad Air (3rd generation, Wi-Fi)", "A12", "arm64", False, (12, 2), (26, 7), "modern"),
    ("iPad11,4", "iPad Air (3rd generation, Cellular)", "A12", "arm64", False, (12, 2), (26, 7), "modern"),
    ("iPad11,6", "iPad (8th generation, Wi-Fi)", "A10 Fusion", "arm64", True, (14, 0), (26, 7), "classic"),
    ("iPad11,7", "iPad (8th generation, Cellular)", "A10 Fusion", "arm64", True, (14, 0), (26, 7), "classic"),
    ("iPad12,1", "iPad (9th generation, Wi-Fi)", "A13", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPad12,2", "iPad (9th generation, Cellular)", "A13", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPad13,1", "iPad Air (4th generation, Wi-Fi)", "A14", "arm64", False, (14, 1), (27, 0), "modern"),
    ("iPad13,2", "iPad Air (4th generation, Cellular)", "A14", "arm64", False, (14, 1), (27, 0), "modern"),
    ("iPad13,4", "iPad Pro 11-inch (3rd gen, M1, Wi-Fi)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,5", "iPad Pro 11-inch (3rd gen, M1, 1TB, Wi-Fi)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,6", "iPad Pro 11-inch (3rd gen, M1, Cellular)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,7", "iPad Pro 11-inch (3rd gen, M1, 1TB, Cellular)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,8", "iPad Pro 12.9-inch (5th gen, M1, Wi-Fi)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,9", "iPad Pro 12.9-inch (5th gen, M1, 1TB, Wi-Fi)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,10", "iPad Pro 12.9-inch (5th gen, M1, Cellular)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,11", "iPad Pro 12.9-inch (5th gen, M1, 1TB, Cellular)", "M1", "arm64", False, (14, 5), (27, 0), "silicon"),
    ("iPad13,16", "iPad Air (5th generation, Wi-Fi)", "M1", "arm64", False, (15, 4), (27, 0), "silicon"),
    ("iPad13,17", "iPad Air (5th generation, Cellular)", "M1", "arm64", False, (15, 4), (27, 0), "silicon"),
    ("iPad13,18", "iPad (10th generation, Wi-Fi)", "A14", "arm64", False, (16, 1), (27, 0), "modern"),
    ("iPad13,19", "iPad (10th generation, Cellular)", "A14", "arm64", False, (16, 1), (27, 0), "modern"),
    ("iPad14,1", "iPad mini (6th generation, Wi-Fi)", "A15", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPad14,2", "iPad mini (6th generation, Cellular)", "A15", "arm64", False, (15, 0), (27, 0), "modern"),
    ("iPad14,3", "iPad Pro 11-inch (4th gen, M2, Wi-Fi)", "M2", "arm64", False, (16, 0), (27, 0), "silicon"),
    ("iPad14,4", "iPad Pro 11-inch (4th gen, M2, Cellular)", "M2", "arm64", False, (16, 0), (27, 0), "silicon"),
    ("iPad14,5", "iPad Pro 12.9-inch (6th gen, M2, Wi-Fi)", "M2", "arm64", False, (16, 0), (27, 0), "silicon"),
    ("iPad14,6", "iPad Pro 12.9-inch (6th gen, M2, Cellular)", "M2", "arm64", False, (16, 0), (27, 0), "silicon"),
    ("iPad14,8", "iPad Air 11-inch (M2, Wi-Fi)", "M2", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad14,9", "iPad Air 11-inch (M2, Cellular)", "M2", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad14,10", "iPad Air 13-inch (M2, Wi-Fi)", "M2", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad14,11", "iPad Air 13-inch (M2, Cellular)", "M2", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad15,3", "iPad Air 11-inch (M3, Wi-Fi)", "M3", "arm64", False, (18, 3), (27, 0), "silicon"),
    ("iPad15,4", "iPad Air 11-inch (M3, Cellular)", "M3", "arm64", False, (18, 3), (27, 0), "silicon"),
    ("iPad15,5", "iPad Air 13-inch (M3, Wi-Fi)", "M3", "arm64", False, (18, 3), (27, 0), "silicon"),
    ("iPad15,6", "iPad Air 13-inch (M3, Cellular)", "M3", "arm64", False, (18, 3), (27, 0), "silicon"),
    ("iPad15,7", "iPad (A16, Wi-Fi)", "A16", "arm64", False, (18, 3), (27, 0), "modern"),
    ("iPad15,8", "iPad (A16, Cellular)", "A16", "arm64", False, (18, 3), (27, 0), "modern"),
    ("iPad16,1", "iPad mini (A17 Pro, Wi-Fi)", "A17 Pro", "arm64", False, (18, 0), (27, 0), "modern"),
    ("iPad16,2", "iPad mini (A17 Pro, Cellular)", "A17 Pro", "arm64", False, (18, 0), (27, 0), "modern"),
    ("iPad16,3", "iPad Pro 11-inch (M4, Wi-Fi)", "M4", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad16,4", "iPad Pro 11-inch (M4, Cellular)", "M4", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad16,5", "iPad Pro 13-inch (M4, Wi-Fi)", "M4", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad16,6", "iPad Pro 13-inch (M4, Cellular)", "M4", "arm64", False, (17, 4), (27, 0), "silicon"),
    ("iPad16,8", "iPad Air 11-inch (M4, Wi-Fi)", "M4", "arm64", False, (26, 3), (27, 0), "silicon"),
    ("iPad16,9", "iPad Air 11-inch (M4, Cellular)", "M4", "arm64", False, (26, 3), (27, 0), "silicon"),
    ("iPad16,10", "iPad Air 13-inch (M4, Wi-Fi)", "M4", "arm64", False, (26, 3), (27, 0), "silicon"),
    ("iPad16,11", "iPad Air 13-inch (M4, Cellular)", "M4", "arm64", False, (26, 3), (27, 0), "silicon"),
    ("iPad17,1", "iPad Pro 11-inch (M5, Wi-Fi)", "M5", "arm64", False, (26, 0), (27, 0), "silicon"),
    ("iPad17,2", "iPad Pro 11-inch (M5, Cellular)", "M5", "arm64", False, (26, 0), (27, 0), "silicon"),
    ("iPad17,3", "iPad Pro 13-inch (M5, Wi-Fi)", "M5", "arm64", False, (26, 0), (27, 0), "silicon"),
    ("iPad17,4", "iPad Pro 13-inch (M5, Cellular)", "M5", "arm64", False, (26, 0), (27, 0), "silicon"),
    ("iPad19,1", "iPad mini (A20 Pro, Wi-Fi)", "A20 Pro", "arm64", False, (27, 0), (27, 0), "modern"),
    ("iPad19,2", "iPad mini (A20 Pro, Cellular)", "A20 Pro", "arm64", False, (27, 0), (27, 0), "modern"),

    # ----------------------------- iPod touch ----------------------------
    ("iPod1,1", "iPod touch (1st generation)", "Samsung S5L8900", "armv7", False, (1, 1), (3, 1), "legacy"),
    ("iPod2,1", "iPod touch (2nd generation)", "Samsung S5L8720", "armv7", False, (2, 1), (4, 2), "legacy"),
    ("iPod3,1", "iPod touch (3rd generation)", "Samsung S5L8922", "armv7", False, (3, 1), (6, 1), "legacy"),
    ("iPod4,1", "iPod touch (4th generation)", "A4", "armv7", False, (4, 1), (6, 1), "legacy"),
    ("iPod5,1", "iPod touch (5th generation)", "A5", "armv7", False, (6, 0), (9, 3), "legacy"),
    ("iPod7,1", "iPod touch (6th generation)", "A8", "arm64", True, (8, 4), (12, 5), "legacy"),
    ("iPod9,1", "iPod touch (7th generation)", "A10 Fusion", "arm64", True, (12, 3), (15, 8), "classic"),
)

MODELS: dict[str, DeviceModel] = {
    row[0]: DeviceModel(*row) for row in _ROWS
}


# ---------------------------------------------------------------------------
# Chip -> CPID (CHIP tag) table.  Only values verified against primary sources
# (Apple Wiki / The iPhone Wiki CHIP tag table, libirecovery irecv_devices,
# ipsw.me platform strings).  M-series and A20 Pro CPIDs are unverified and
# deliberately absent.
# ---------------------------------------------------------------------------

CHIP_CPIDS: dict[str, int] = {
    # Samsung-made pre-A chips
    "Samsung S5L8900": 0x8900,   # iPhone (1st gen), iPhone 3G, iPod touch 1
    "Samsung S5L8720": 0x8720,   # iPod touch 2
    "Samsung S5L8920": 0x8920,   # iPhone 3GS
    "Samsung S5L8922": 0x8922,   # iPod touch 3
    # Apple A-series
    "A4": 0x8930,                # S5L8930 (iPhone 4, iPad 1, iPod touch 4)
    "A5": 0x8940,                # iPhone 4S; iPad 2/mini use 0x8942, see _CPID_VARIANTS
    "A5X": 0x8945,               # iPad (3rd generation)
    "A6": 0x8950,                # S5L8950 (iPhone 5/5c).  NOTE: the brief cited
                                 # 0x8955 as "A6", but 0x8955 = S5L8955 = A6X (iPad 4)
    "A6X": 0x8955,               # S5L8955 (iPad 4th generation)
    "A7": 0x8960,                # S5L8960 (S5L8965 also reports 0x8960)
    "A8": 0x7000,                # T7000
    "A8X": 0x7001,               # T7001
    "A9": 0x8000,                # S8000 Samsung fab; TSMC 0x8003 in _CPID_VARIANTS
    "A9X": 0x8001,               # S8001
    "A10 Fusion": 0x8010,        # T8010
    "A10X": 0x8011,              # T8011
    "A11": 0x8015,               # T8015
    "A12": 0x8020,               # T8020
    "A12X": 0x8027,              # T8027 -- A12X and A12Z share this CPID
    "A12Z": 0x8027,
    "A13": 0x8030,               # T8030
    "A14": 0x8101,               # T8101
    "A15": 0x8110,               # T8110
    "A16": 0x8120,               # T8120
    "A17 Pro": 0x8130,           # T8130
    "A18": 0x8140,               # T8140a; A18 Pro (T8140) reports the same CPID
    "A18 Pro": 0x8140,
    "A19": 0x8150,               # A19 and A19 Pro (T8150) share 0x8150
    "A19 Pro": 0x8150,
}

# Additional real-world CPIDs that alias to an existing chip (kept out of
# CHIP_CPIDS because that mapping is one value per chip name).
_CPID_VARIANTS: dict[int, str] = {
    0x8003: "A9",    # A9 TSMC (S8003)
    0x8942: "A5",    # A5 (iPad 2 / iPad mini)
    0x8947: "A5",    # A5 rev B
}

# cpid -> chip; first entry wins for shared CPIDs (A12X before A12Z, etc.).
_CPID_TO_CHIP: dict[int, str] = {}
for _chip, _cpid in CHIP_CPIDS.items():
    _CPID_TO_CHIP.setdefault(_cpid, _chip)
for _cpid, _chip in _CPID_VARIANTS.items():
    _CPID_TO_CHIP.setdefault(_cpid, _chip)

# The checkm8-vulnerable chips: A7, A8, A8X, A9, A9X, A10 Fusion, A10X, A11.
_CHECKM8_CHIPS: frozenset[str] = frozenset(
    ("A7", "A8", "A8X", "A9", "A9X", "A10 Fusion", "A10X", "A11")
)


def lookup(product_type: str) -> DeviceModel | None:
    """Return the DeviceModel for a product type, or None if unknown."""
    return MODELS.get(product_type)


def name_for(product_type: str) -> str | None:
    """Return the marketing name for a product type, or None if unknown."""
    model = MODELS.get(product_type)
    return model.name if model is not None else None


def parse_version(version: str) -> tuple[int, int]:
    """Parse "17.4.1" -> (17, 4), "16" -> (16, 0); anything unparsable -> (0, 0).

    Only major and minor are kept; the patch component is dropped.
    """
    if not isinstance(version, str):
        return (0, 0)
    parts = version.strip().split(".")
    if not parts or not parts[0].isdigit():
        return (0, 0)
    major = int(parts[0])
    minor = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    return (major, minor)


def _coerce_cpid(cpid: int) -> int | None:
    """Normalise an int like 0x8950 (or a "0x8950"/decimal string) to an int."""
    if isinstance(cpid, int) and not isinstance(cpid, bool):
        return cpid
    if isinstance(cpid, str):
        text = cpid.strip()
        try:
            return int(text, 16) if text[:2].lower() == "0x" else int(text, 10)
        except ValueError:
            return None
    return None


def cpid_to_chip(cpid: int) -> str:
    """Map a chip id (e.g. 0x8015) to its chip string (e.g. "A11").

    Returns "Unknown" when the CPID is not in CHIP_CPIDS (or its known
    variant aliases).
    """
    value = _coerce_cpid(cpid)
    if value is None:
        return "Unknown"
    return _CPID_TO_CHIP.get(value, "Unknown")


def is_checkm8(cpid: int) -> bool:
    """True if the CPID maps to a checkm8-vulnerable chip (A7..A11 inclusive)."""
    return cpid_to_chip(cpid) in _CHECKM8_CHIPS
