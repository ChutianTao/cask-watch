"""Cross-source matching: score search results against the LCBO anchor product.

For each provider's search, we get N candidate results. The matcher scores
each candidate against the anchor (LCBO) product and keeps only those above
a confidence threshold.
"""

from enum import Enum

from rapidfuzz import fuzz

from whiskycompare.models.whiskey import PricePoint, WhiskyCategory, WhiskyProduct

MATCH_THRESHOLD = 70  # overall score must be >= this to be considered a match


def _brand_similarity(anchor_brand: str, candidate_name: str) -> float:
    """Score how well the candidate name matches the anchor brand.

    Uses token_sort_ratio which handles word reordering (e.g.,
    'Macallan' vs 'The Macallan Sherry Oak 12-Year-Old').
    """
    anchor_lower = anchor_brand.lower()
    candidate_lower = candidate_name.lower()
    ratio = fuzz.token_sort_ratio(anchor_lower, candidate_lower)
    # Bonus if brand appears as a contiguous substring
    if anchor_lower in candidate_lower:
        ratio = max(ratio, 90)
    return float(ratio)


def _age_match(anchor_age: int | None, candidate_name: str) -> float:
    """Score age statement match between anchor and candidate.

    Returns 100 for exact match, 85 for close (±1 year),
    50 for NAS on both sides, 0 for mismatch.
    """
    import re

    # Extract age from candidate name
    age_patterns = [
        r"(\d+)\s*year\s*old",
        r"(\d+)\s*yr",
        r"(\d+)\s*yo",
    ]
    candidate_age: int | None = None
    for pat in age_patterns:
        m = re.search(pat, candidate_name, re.IGNORECASE)
        if m:
            candidate_age = int(m.group(1))
            break

    # Both have age statements
    if anchor_age is not None and candidate_age is not None:
        if anchor_age == candidate_age:
            return 100.0
        if abs(anchor_age - candidate_age) == 1:
            return 85.0
        return 0.0

    # Both NAS
    if anchor_age is None and candidate_age is None:
        return 50.0  # neutral score — neither helps nor hurts

    # One has age, other doesn't — mild penalty
    return 30.0


def _category_match(anchor_cat: WhiskyCategory, candidate_name: str) -> float:
    """Score category match based on keywords in the candidate name.

    We can't reliably determine category from a name string alone,
    so this is a keyword heuristic.
    """
    name_lower = candidate_name.lower()
    cat = anchor_cat

    # Category keyword signals
    signals = {
        WhiskyCategory.SINGLE_MALT: ["single malt", "single malt scotch"],
        WhiskyCategory.BLENDED: ["blended", "blend"],
        WhiskyCategory.BLENDED_MALT: ["blended malt", "vatted malt", "pure malt"],
        WhiskyCategory.BOURBON: ["bourbon", "straight bourbon", "kentucky"],
        WhiskyCategory.RYE: ["rye", "straight rye"],
        WhiskyCategory.IRISH: ["irish whiskey", "irish", "single pot still"],
        WhiskyCategory.JAPANESE: ["japanese", "japan"],
        WhiskyCategory.CANADIAN: ["canadian", "canada"],
    }

    expected = signals.get(cat, [])
    if not expected:
        return 50.0

    for s in expected:
        if s in name_lower:
            return 100.0

    # No signal detected — uncertain
    return 40.0


def _volume_proximity(anchor_vol: int, candidate_vol: int | None) -> float:
    """Score how close the candidate's volume is to the anchor.

    Exact match = 100, ±10% = 90, ±25% = 70, otherwise 40.
    If candidate volume is unknown, return 50 (neutral).
    """
    if candidate_vol is None:
        return 50.0

    diff_pct = abs(candidate_vol - anchor_vol) / anchor_vol * 100

    if diff_pct == 0:
        return 100.0
    if diff_pct <= 10:
        return 90.0
    if diff_pct <= 25:
        return 70.0
    return 40.0


def score_match(anchor: WhiskyProduct, candidate: PricePoint) -> float:
    """Compute a weighted match score (0-100) between an anchor product
    and a candidate price point from another provider.

    Weights:
        Brand similarity: 40%
        Age match:        25%
        Category match:   20%
        Volume proximity: 15%

    Returns a float from 0 to 100. Values >= MATCH_THRESHOLD (70)
    are considered a match.
    """
    brand = _brand_similarity(anchor.brand, candidate.product_name) * 0.40
    age = _age_match(anchor.age_years, candidate.product_name) * 0.25
    cat = _category_match(anchor.category, candidate.product_name) * 0.20
    vol = _volume_proximity(anchor.volume_ml, candidate.volume_ml) * 0.15

    return brand + age + cat + vol


def best_match(
    anchor: WhiskyProduct,
    candidates: list[PricePoint],
    threshold: float = MATCH_THRESHOLD,
) -> PricePoint | None:
    """Pick the best-matching candidate above the threshold.

    If multiple candidates pass the threshold, picks the one with the
    highest score. On score ties, picks the cheaper one.
    """
    best: tuple[float, PricePoint] | None = None

    for c in candidates:
        score = score_match(anchor, c)
        if score < threshold:
            continue
        if best is None or score > best[0]:
            best = (score, c)
        elif score == best[0] and c.price_local < best[1].price_local:
            best = (score, c)

    return best[1] if best else None
