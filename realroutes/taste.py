"""Riders' taste in cars (normal Rides mode): what they say about the colour, the livery and the model when they get in.

A rider's taste comes from their name, so the same rider likes the same things every time. The car's paint, skin and
model name arrive from the game (the "car" message). Nothing here changes the rating: a car a rider likes only
earns a slightly bigger tip.
"""
import colorsys
import random

# models and configuration words that mark a supercar or a sports car (lower case, matched inside the model, name and configuration)
SUPER = ("bolide", "scintilla", "supercar", "hypercar")
SPORTY = ("sbr", "vivace", "bastion", "barstow", "burnside", "wendover", "sunburst_sport", " gt", "_gt", "turbo", "sport", "coupe",
          "rally", "race", "drift", "muscle", "roadster", "cabrio", "miramar")
# models and configuration words that mark a luxury car (premium saloons, limousines, grand tourers)
LUXURY = ("etk800", "etkc", "etki", "etk 800", "k-series", "limo", "luxury", "luxe", "premium", "executive", "royal", "landau",
          "prestige", "signature", "platinum")
# long-distance riders pay more for a nicer car: (label, fare multiplier)
CLASS_BONUS = {"super": ("Supercar", 1.6), "luxury": ("Luxury", 1.45), "sport": ("Sports car", 1.3)}
FAMILIES = ["red", "orange", "yellow", "green", "blue", "purple", "pink", "black", "white", "grey", "brown"]


def car_class(car):
    """'super', 'luxury', 'sport' or None for the player's car (the game's "car" message: model, name, type, cfg)."""
    if not car:
        return None
    kind = " ".join(str(car.get(k) or "") for k in ("model", "name", "type", "cfg")).lower()
    if any(w in kind for w in SUPER):
        return "super"
    if any(w in kind for w in LUXURY):
        return "luxury"
    if any(w in kind for w in SPORTY):
        return "sport"
    return None


def colour_name(rgb):
    """A plain colour word for a paint colour (r, g, b in 0..1), and its family for tastes."""
    try:
        r, g, b = [max(0.0, min(1.0, float(x))) for x in rgb[:3]]
    except (TypeError, ValueError, IndexError):
        return None, None
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    h *= 360
    if v < 0.13:
        return "black", "black"
    if s < 0.12:
        if v > 0.86:
            return "white", "white"
        return ("silver", "grey") if v > 0.5 else ("grey", "grey")
    if h < 15 or h >= 345:
        return ("pink", "pink") if (s < 0.55 and v > 0.75) else ("red", "red") if v > 0.35 else ("maroon", "red")
    if h < 40:
        if v < 0.55:
            return "brown", "brown"
        return ("cream", "white") if s < 0.3 else ("orange", "orange")
    if h < 65:
        return ("cream", "white") if (s < 0.3 and v > 0.7) else ("yellow", "yellow")
    if h < 165:
        return "green", "green"
    if h < 195:
        return "teal", "blue"
    if h < 255:
        return "blue", "blue"
    if h < 290:
        return "purple", "purple"
    return ("pink", "pink") if (s < 0.6 and v > 0.7) else ("magenta", "pink")


def livery_name(skin):
    """A skin id as words, or None for the plain factory paint."""
    if not skin or not isinstance(skin, str):
        return None
    s = skin.strip().rsplit("/", 1)[-1]                # a part path such as /paint_design/lansdale_skin_itashamiku
    if "_skin_" in s.lower():                         # a part id such as lansdale_skin_itashamiku
        s = s.lower().split("_skin_", 1)[1]
    s = s.lower()
    if s in ("", "base", "default", "none", "nil", "factory"):
        return None
    s = s.replace("_", " ").replace("-", " ")
    for word in ("itasha", "anime"):                   # run-together ids: itashamiku -> itasha miku
        if s.startswith(word) and len(s) > len(word) and s[len(word)] != " ":
            s = word + " " + s[len(word):]
    return s.title()


def taste(name):
    """This rider's likes: two favourite colour families, one they dislike, and how they feel about loud paint jobs."""
    rng = random.Random("taste|" + str(name))
    fams = FAMILIES[:]
    rng.shuffle(fams)
    return {"likes": fams[:2], "dislikes": fams[2], "livery": rng.choices(["loves", "meh", "loud"], [0.5, 0.35, 0.15])[0],
            "chatty": rng.random() < 0.7, "model_fan": rng.random() < 0.25}


def _a(word):
    return "an" if word[0] in "aeiou" else "a"


def remark(name, car, dmg=0.0, rng=random):
    """(what the rider says as they get in, how much they like the car -1..+1), or (None, 0) when they say nothing."""
    t = taste(name)
    if not car or not t["chatty"] or rng.random() > 0.8:
        return None, 0.0
    col, fam = colour_name(car.get("rgb") or [])
    liv = livery_name(car.get("skin"))
    nm = car.get("name")
    options, score = [], 0.0
    if dmg and dmg > 0.25:
        options.append(("Uh, is the car supposed to look like that?", -0.3))
    if liv and "miku" in liv.lower():
        options += [("Wait, is that Hatsune Miku on your car? That's so cool!", 1.0), ("Miku! You have great taste.", 1.0)]
    if liv:
        if t["livery"] == "loves":
            options += [(f"That paint job is amazing! Is that the {liv}?", 1.0), ("Wow, the livery is something else.", 1.0)]
        elif t["livery"] == "loud":
            options.append(("That's a very... bold paint job. I like it, I think.", -0.3))
        else:
            options.append((f"Interesting design on the car. {liv}, right?", 0.3))
    if col:
        if fam in t["likes"]:
            options += [(f"Oh, I love {_a(col)} {col} car!", 1.0), (f"{col.title()}! My favourite colour. Good start.", 1.0)]
        elif fam == t["dislikes"]:
            options.append((f"{col.title()}, huh. Not my colour, but it's a nice car.", -0.4))
        else:
            options.append((f"Nice {col} paint, very clean.", 0.3))
    if nm and (t["model_fan"] or not options):
        options += [(f"Is this {_a(nm)} {nm}? I've always wanted to ride in one.", 0.6), (f"{_a(nm).title()} {nm}! My uncle had one.", 0.4)]
    kind = ((car.get("model") or "") + " " + (nm or "") + " " + (car.get("type") or "") + " " + (car.get("cfg") or "")).lower()
    if "school" in kind:
        options += [("Wait, a school bus? I haven't been on one of these since I was ten.", 1.0),
                    ("Can I sit at the back? That's where the cool kids sat.", 1.0)]
    elif any(w in kind for w in SUPER):
        options += [("Whoa, is this a supercar? Please don't scare me too much.", 1.0),
                    ("This thing looks like it costs more than my house.", 1.0)]
    elif any(w in kind for w in SPORTY):
        options += [("Oh, a sports car! This is going to be fun.", 1.0), ("Nice, this thing looks quick.", 1.0)]
    elif "bus" in kind:
        options += [("A whole bus just for me? Fancy.", 0.8), ("Is this a real bus? Do I need a ticket?", 0.5)]
    elif any(w in kind for w in ("truck", "pickup", "van", "semi", "tractor")):
        options += [("Oh, we're going in the big one. I like it.", 0.8), ("Nice and high up. I can see everything from here.", 0.8)]
    if not options:
        return None, 0.0
    # the livery and favourite colour remarks win when they exist
    strong = [o for o in options if o[1] >= 1.0] or options
    text, score = rng.choice(strong)
    return text, score


def goodbye(name, car, score, rng=random):
    """A parting word about the car for a rider who liked it, or None."""
    if score < 0.5:
        return None
    col, _ = colour_name((car or {}).get("rgb") or [])
    nm = (car or {}).get("name")
    return rng.choice([x for x in [f"Love the {col} car, by the way." if col else None,
                                   f"Great {nm}, by the way." if nm else None,
                                   "Lovely car, by the way."] if x])
