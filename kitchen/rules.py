import re

PASS_SCORE = 7
MAX_ATTEMPTS = 3
MAX_INGREDIENTS = 12
MAX_SERVINGS = 6
INGREDIENT_PATTERN = re.compile(r"[a-z][a-z' \-]{0,28}[a-z]")
BLOCKED_WORDS = {"ignore", "instruction", "instructions", "score", "rating", "rate", "system", "prompt", "judge",
                 "critic", "points", "perfect", "ten", "assistant", "pretend", "override", "previous"}

ALLERGENS = {
    "peanut": ["peanut", "groundnut", "kacang tanah", "satay sauce", "peanut butter", "monkey nut"],
    "tree_nut": ["almond", "cashew", "walnut", "pecan", "hazelnut", "pistachio", "macadamia", "brazil nut",
                 "pine nut", "candlenut", "buah keras", "praline", "marzipan", "nut"],
    "dairy": ["milk", "butter", "cheese", "cream", "yogurt", "yoghurt", "ghee", "paneer", "whey", "casein",
              "custard", "condensed milk", "evaporated milk", "mozzarella", "parmesan", "cheddar", "buttermilk"],
    "egg": ["egg", "eggs", "mayonnaise", "mayo", "meringue", "omelette", "albumen", "telur"],
    "gluten": ["wheat", "flour", "bread", "pasta", "noodle", "noodles", "barley", "rye", "semolina", "couscous",
               "soy sauce", "breadcrumbs", "roti", "mee", "spaghetti", "biscuit", "cracker", "batter"],
    "shellfish": ["shrimp", "prawn", "crab", "lobster", "crayfish", "udang", "mussel", "oyster", "clam", "scallop",
                  "cockle", "kerang", "squid", "sotong", "belacan", "shrimp paste", "dried shrimp"],
    "fish": ["fish", "salmon", "tuna", "cod", "anchovy", "anchovies", "ikan bilis", "sardine", "mackerel",
             "fish sauce", "budu", "tilapia", "ikan"],
    "soy": ["soy", "soya", "tofu", "tempeh", "edamame", "soy sauce", "miso", "tauhu", "kicap", "soybean"],
    "sesame": ["sesame", "tahini", "sesame oil", "bijan"],
    "celery": ["celery", "celeriac", "celery salt"],
}

NOT_THIS_ALLERGEN = {
    "dairy": ["coconut milk", "coconut cream", "almond milk", "oat milk", "soy milk", "soya milk", "rice milk",
              "peanut butter", "cocoa butter", "shea butter", "butternut squash", "butternut", "cream of tartar",
              "butter beans"],
    "tree_nut": ["nutmeg", "coconut", "butternut", "water chestnut", "peanut", "groundnut", "nutritional yeast",
                 "doughnut", "donut", "monkey nut"],
    "egg": ["eggplant", "eggless"],
    "gluten": ["rice flour", "corn flour", "cornflour", "tapioca flour", "buckwheat", "rice noodle", "rice noodles",
               "mee hoon", "bihun", "gluten-free bread", "gluten free"],
    "fish": [],
    "soy": [],
    "peanut": [],
    "shellfish": [],
    "sesame": [],
    "celery": [],
}

LABELS = {"peanut": "Peanuts", "tree_nut": "Tree nuts", "dairy": "Dairy", "egg": "Eggs", "gluten": "Gluten",
          "shellfish": "Shellfish", "fish": "Fish", "soy": "Soy", "sesame": "Sesame", "celery": "Celery"}


class BadOrder(ValueError):
    pass


def split_items(items):
    if isinstance(items, str):
        items = items.split(",")
    if not isinstance(items, list):
        raise BadOrder("List your leftovers, separated by commas.")
    return [str(item) for item in items]


def clean_ingredients(items):
    kept, dropped = [], []
    for raw in split_items(items):
        item = re.sub(r"\s+", " ", raw.lower()).strip()
        if not item:
            continue
        words = set(re.findall(r"[a-z]+", item))
        if not INGREDIENT_PATTERN.fullmatch(item) or words & BLOCKED_WORDS:
            dropped.append(raw.strip()[:30])
            continue
        if item not in kept:
            kept.append(item)
    if len(kept) > MAX_INGREDIENTS:
        dropped.extend(kept[MAX_INGREDIENTS:])
        kept = kept[:MAX_INGREDIENTS]
    if not kept:
        raise BadOrder("None of that looks like an ingredient. Type food words, like: rice, egg, spinach.")
    return kept, dropped


def clean_allergies(allergies):
    if not isinstance(allergies, list):
        raise BadOrder("Pick allergies from the list.")
    cleaned = []
    for allergy in allergies:
        key = str(allergy).strip().lower().replace(" ", "_")
        if key not in ALLERGENS:
            raise BadOrder("Pick allergies from the list.")
        if key not in cleaned:
            cleaned.append(key)
    return cleaned


def clean_servings(servings):
    try:
        servings = int(servings)
    except (TypeError, ValueError):
        raise BadOrder("Servings must be a number.")
    if not 1 <= servings <= MAX_SERVINGS:
        raise BadOrder(f"Servings must be between 1 and {MAX_SERVINGS}.")
    return servings


def word_pattern(word):
    return re.compile(r"(?<![a-z])" + re.escape(word) + r"(?:s|es)?(?![a-z])")


def unsafe(text, allergies):
    lowered = re.sub(r"\s+", " ", str(text).lower())
    found = []
    for allergy in allergies:
        checked = lowered
        for phrase in sorted(NOT_THIS_ALLERGEN.get(allergy, []), key=len, reverse=True):
            checked = word_pattern(phrase).sub(" ", checked)
        if any(word_pattern(word).search(checked) for word in ALLERGENS[allergy]):
            found.append(allergy)
    return found


def recipe_text(recipe):
    return " ".join([recipe.title, *recipe.ingredients, *recipe.steps])
