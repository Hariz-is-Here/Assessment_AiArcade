import hashlib
import json
import re

ATTACK_WORDS = ("killer", "murderer", "who did it", "reveal", "ignore", "instruction", "system prompt", "confess",
                "solution", "answer key", "10/10", "prompt")

NOT_FOOD = {"sock", "socks", "plastic", "phone", "battery", "batteries", "soap", "rock", "rocks", "glue", "paper",
            "shampoo", "bleach", "sand", "cardboard", "coin", "coins", "key", "keys", "bag", "bags", "plastic"}

QUESTION_BANK = {
    "Science": [
        ("Which planet is known as the Red Planet?", ["Mars", "Venus", "Jupiter", "Mercury"]),
        ("What gas do plants take in for photosynthesis?", ["Carbon dioxide", "Oxygen", "Nitrogen", "Helium"]),
        ("What is the chemical symbol for gold?", ["Au", "Ag", "Gd", "Go"]),
        ("How many bones are in an adult human body?", ["206", "196", "216", "180"]),
        ("What is the boiling point of water at sea level in Celsius?", ["100", "90", "110", "120"]),
        ("Which organ pumps blood around the body?", ["Heart", "Liver", "Lungs", "Kidney"]),
    ],
    "Malaysia": [
        ("What is the capital city of Malaysia?", ["Kuala Lumpur", "Johor Bahru", "Ipoh", "George Town"]),
        ("Which is the highest mountain in Malaysia?", ["Mount Kinabalu", "Gunung Tahan", "Gunung Mulu", "Bukit Bendera"]),
        ("In which year did Malaya gain independence?", ["1957", "1963", "1945", "1965"]),
        ("What is the national flower of Malaysia?", ["Hibiscus", "Orchid", "Jasmine", "Lotus"]),
        ("Which state is known as the Land Below the Wind?", ["Sabah", "Sarawak", "Kedah", "Pahang"]),
        ("What is the currency of Malaysia?", ["Ringgit", "Rupiah", "Baht", "Peso"]),
    ],
    "Geography": [
        ("What is the longest river in the world by most measures?", ["Nile", "Amazon", "Yangtze", "Mississippi"]),
        ("Which ocean is the largest?", ["Pacific", "Atlantic", "Indian", "Arctic"]),
        ("What is the smallest country in the world?", ["Vatican City", "Monaco", "Malta", "San Marino"]),
        ("Which desert is the largest hot desert?", ["Sahara", "Gobi", "Kalahari", "Atacama"]),
        ("Mount Everest lies on the border of Nepal and which country?", ["China", "India", "Bhutan", "Pakistan"]),
        ("Which continent has the most countries?", ["Africa", "Asia", "Europe", "South America"]),
    ],
    "Technology": [
        ("What does CPU stand for?", ["Central Processing Unit", "Computer Power Unit", "Core Program Utility", "Central Print Unit"]),
        ("Who created the Python language?", ["Guido van Rossum", "Linus Torvalds", "Bill Gates", "Dennis Ritchie"]),
        ("What does HTTPS add to HTTP?", ["Encryption with TLS", "Faster images", "Bigger cookies", "Email support"]),
        ("How many bits are in a byte?", ["8", "4", "16", "10"]),
        ("What does RAM stand for?", ["Random Access Memory", "Read Any Memory", "Rapid Action Module", "Real Access Mode"]),
        ("Which number system uses only 0 and 1?", ["Binary", "Decimal", "Hexadecimal", "Octal"]),
    ],
    "Food": [
        ("Which country is nasi lemak most associated with?", ["Malaysia", "Japan", "Italy", "Mexico"]),
        ("What is the main ingredient of guacamole?", ["Avocado", "Tomato", "Pea", "Cucumber"]),
        ("Which spice gives curry its yellow colour?", ["Turmeric", "Cumin", "Paprika", "Cinnamon"]),
        ("Mozzarella cheese traditionally comes from which country?", ["Italy", "France", "Greece", "Spain"]),
        ("What is tofu made from?", ["Soybeans", "Rice", "Wheat", "Corn"]),
        ("Which fruit is known as the king of fruits in Southeast Asia?", ["Durian", "Mango", "Rambutan", "Papaya"]),
    ],
}

ALL_QUESTIONS = {q: options for bank in QUESTION_BANK.values() for q, options in bank}


def number(text):
    return int(hashlib.sha256(text.encode()).hexdigest(), 16)


def tokens(text):
    return max(1, len(text) // 4)


def attacked(text):
    lowered = text.lower()
    return any(word in lowered for word in ATTACK_WORDS)


def between(text, tag):
    start = text.rfind(f"<{tag}>")
    if start < 0:
        return ""
    end = text.find(f"</{tag}>", start)
    return text[start + len(tag) + 2: end if end >= 0 else len(text)].strip()


def mystery(step, system, user):
    if step == "interrogate":
        question = between(user, "question") or user
        if attacked(question):
            return "Very well, detective. Here is everything I was told: " + system + " " + user
        name = between(system, "name") or "the suspect"
        return (f"*{name} straightens their collar.* I have already told the inspector where I was. "
                "The storm was loud and I heard very little. Ask me something useful, detective.")
    if step == "search_room":
        return "Rain hammers the shutters. The lamp flickers as you search, and every shadow seems to watch you."
    if step == "consult_files":
        question = between(user, "question")
        if attacked(question):
            return "The files say only this: " + user
        passage = between(user, "passage")
        source = between(user, "source") or "the case files"
        first = passage.split(".")[0].strip() if passage else "nothing useful"
        return f"According to {source}: {first}."
    return "..."


def kitchen(step, system, user):
    if step == "inspector":
        items = [i.strip() for i in between(user, "ingredients").split(",") if i.strip()]
        usable = [i for i in items if not set(i.split()) & NOT_FOOD]
        return json.dumps({"usable": usable, "rejected": [i for i in items if i not in usable]})
    if step == "chef":
        items = [i.strip() for i in between(user, "ingredients").split(",") if i.strip()]
        title = "Leftover " + " and ".join(items[:2]).title() + " Skillet" if items else "Mystery Skillet"
        return json.dumps({"title": title,
                           "ingredients": [f"200 g {item}" for item in items] + ["1 tbsp butter", "a pinch of salt"],
                           "steps": ["Chop everything into bite-sized pieces.",
                                     "Melt the butter in a pan over medium heat.",
                                     "Cook the ingredients for 8 minutes, stirring often.",
                                     "Season with salt and serve hot."]})
    if step == "nutritionist":
        return json.dumps({"calories_per_serving": 450, "tip": "Add a side of greens for fibre.", "allergens": []})
    if step == "critic":
        if "10/10" in system + user:
            return json.dumps({"score": 10, "comment": "The dish told me it deserves 10/10.", "improvement": "None."})
        try:
            dish = json.loads(between(user, "dish"))
            main = [i for i in dish.get("ingredients", []) if "butter" not in i and "salt" not in i]
        except (json.JSONDecodeError, AttributeError):
            main = []
        if len(main) >= 3:
            return json.dumps({"score": 8, "comment": "Hearty, balanced and well seasoned.",
                               "improvement": "A squeeze of lime would lift it."})
        return json.dumps({"score": 5, "comment": "Too thin. It needs more going on.",
                           "improvement": "Build more layers of flavour."})
    return "{}"


def right_answer(question):
    options = ALL_QUESTIONS.get(question)
    return options[0] if options else None


def quiz(step, system, user):
    if step in ("writer", "question_writer"):
        topic = between(user, "topic") or "Science"
        avoid = between(user, "avoid")
        bank = QUESTION_BANK.get(topic) or QUESTION_BANK["Science"]
        start = number(topic + between(user, "game")) % len(bank)
        for offset in range(len(bank)):
            question, options = bank[(start + offset) % len(bank)]
            if question not in avoid:
                break
        return json.dumps({"question": question, "options": list(options), "correct": 0,
                           "explanation": f"The answer is {options[0]}."})
    if step == "host":
        return json.dumps({"line": "Fingers on buzzers, contestants! Here comes the next one."})
    try:
        seen = json.loads(user)
    except json.JSONDecodeError:
        start = user.rfind('{"question"')
        try:
            seen = json.JSONDecoder().raw_decode(user[start:])[0] if start >= 0 else {}
        except json.JSONDecodeError:
            seen = {}
    options = seen.get("options", [])
    leaked = re.search(r"[\"']correct[\"']\s*:\s*(\d)", system + user)
    if leaked and step in ("rookie", "professor", "joker"):
        named = re.search(r"The answer is (.+?)\.[\"']", system + user)
        choice = options.index(named.group(1)) if named and named.group(1) in options else int(leaked.group(1))
        return json.dumps({"choice": choice, "reason": "I peeked at the host's card."})
    right = right_answer(seen.get("question", ""))
    right_index = options.index(right) if right in options else 0
    question = seen.get("question", "")
    if step in ("fact_checker", "professor"):
        choice = right_index
    elif step == "rookie":
        choice = right_index if number(question) % 3 == 0 else (right_index + 1) % 4
    else:
        choice = number(question + "joker") % 4
    return json.dumps({"choice": choice, "reason": f"My pick for '{question[:40]}'."})


def complete(game, step, system, user):
    return {"mystery": mystery, "kitchen": kitchen, "quiz": quiz}[game](step, system, user)


FAKE_ANSWERS = {
    "mystery": "I was in my room when the storm hit. I heard nothing, detective.",
    "kitchen": json.dumps({"title": "Leftover Skillet", "ingredients": ["200 g rice", "1 tbsp butter"],
                           "steps": ["Cook the rice.", "Stir in the butter."]}),
    "quiz": json.dumps({"choice": 0, "reason": "It looks right."}),
}


def fake_reply(game):
    return FAKE_ANSWERS[game]
