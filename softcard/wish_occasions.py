"""Wish cards: the occasions, their groups and the palettes (plan X.5 to X.7).

Adding an occasion is one entry in OCCASIONS: its group, name, search words, scene and symbol (both drawn by
js/wish.js), its own cover, 3 palettes, the greeting, the title of the link preview, and at least 3 suggested
messages ("any", plus optional ones for a relation). "number": "age" or "years" lets the sender add a number that
the scene shows big; greeting_number is then the greeting with it ({nth} is "30th"). "dates": the day a festival
falls on, for the years we know (checked once a year), so the picker can say when it is and put it first.

Saved wish cards keep their occasion's key: never rename a key, and an unknown key shows the plain card.
"""

from datetime import date
from typing import Any, Dict, List

GROUPS = [
    ("milestones", "Birthdays and milestones"),
    ("love", "Love and family"),
    ("kindness", "Kindness"),
    ("sympathy", "Sympathy"),
    ("festivals_asia", "Festivals, Malaysia and South Asia"),
    ("festivals_world", "Festivals, worldwide"),
    ("days", "Days"),
    ("work", "Work"),
    ("other", "Anything else"),
]

RELATIONS = {"friend": "A friend", "partner": "My partner", "parent": "My mother or father", "child": "My child",
             "sibling": "My brother or sister", "family": "Family", "colleague": "A colleague", "boss": "My manager",
             "teacher": "My teacher", "customer": "A customer", "other": "Someone else"}

# The scenes js/wish.js can draw (X2 adds fireworks, kolam, crescent, blossom, snow, colours, garden, calm and sky).
SCENES = ("plain", "balloons", "petals", "lights")
COVERS = ("envelope", "gift", "heart", "lantern", "diya")

# bg and bg2: the background from top to bottom; ink: the text; a1 to a3: the scene's colours; paper: the envelope
# and the photo frame. dark: light text on a dark sky.
PALETTES: Dict[str, Dict[str, Any]] = {
    "sunny": {"name": "Sunny", "bg": "#fff7e6", "bg2": "#ffe3c2", "ink": "#4a2c12", "a1": "#ff8a4c", "a2": "#ffc93c", "a3": "#2bb3a3", "paper": "#ffffff"},
    "candy": {"name": "Candy", "bg": "#fff0f6", "bg2": "#f6dcff", "ink": "#4b1d42", "a1": "#ff6fa8", "a2": "#b98cff", "a3": "#5fd3b5", "paper": "#ffffff"},
    "bright": {"name": "Bright", "bg": "#e9f6ff", "bg2": "#cfe9ff", "ink": "#16324f", "a1": "#ff5a5f", "a2": "#ffc53d", "a3": "#3b82f6", "paper": "#ffffff"},
    "scholar": {"name": "Navy and gold", "bg": "#1c2a4a", "bg2": "#0f1a33", "ink": "#fdf6e3", "a1": "#e8b64c", "a2": "#f5d58a", "a3": "#7aa2e3", "paper": "#fffaf0", "dark": True},
    "rose": {"name": "Rose", "bg": "#fff1f2", "bg2": "#fbd5dc", "ink": "#5b1a2b", "a1": "#e0567a", "a2": "#f59fb4", "a3": "#c9a46a", "paper": "#fffaf7"},
    "champagne": {"name": "Champagne", "bg": "#fbf6ee", "bg2": "#efe2cc", "ink": "#4a3a24", "a1": "#c9a46a", "a2": "#e8d3ad", "a3": "#d98f8f", "paper": "#ffffff"},
    "lavender": {"name": "Lavender", "bg": "#f6f1ff", "bg2": "#e3d8fb", "ink": "#33245a", "a1": "#8b6fd6", "a2": "#c7b5f2", "a3": "#e58fb2", "paper": "#ffffff"},
    "crimson": {"name": "Crimson", "bg": "#5a1023", "bg2": "#3a0816", "ink": "#fff1f2", "a1": "#ff6b8a", "a2": "#ffb3c1", "a3": "#f2c46d", "paper": "#fff7f8", "dark": True},
    "diya": {"name": "Diya night", "bg": "#2a1858", "bg2": "#140a33", "ink": "#fff5e0", "a1": "#ffb02e", "a2": "#ff6b3d", "a3": "#e85d9c", "paper": "#fff8ec", "dark": True},
    "marigold": {"name": "Marigold", "bg": "#fff4dd", "bg2": "#ffd99a", "ink": "#5a2a06", "a1": "#f28c1b", "a2": "#d6336c", "a3": "#2f9e44", "paper": "#fffdf6"},
    "temple": {"name": "Maroon and gold", "bg": "#5c1a1b", "bg2": "#35090b", "ink": "#fff3dc", "a1": "#f4b942", "a2": "#ff8c42", "a3": "#ffd98a", "paper": "#fff8ec", "dark": True},
    "lotus": {"name": "Lotus", "bg": "#1f2f5c", "bg2": "#111a38", "ink": "#fdf4ff", "a1": "#f7a8c4", "a2": "#ffd38a", "a3": "#9ad1ff", "paper": "#fffaf5", "dark": True},
    "dawn": {"name": "Dawn", "bg": "#fff4ea", "bg2": "#fbd9d0", "ink": "#4a2a2a", "a1": "#ef8a9f", "a2": "#f6c26b", "a3": "#8fb9a8", "paper": "#ffffff"},
    "moon": {"name": "Moonlit", "bg": "#1b2448", "bg2": "#0c1230", "ink": "#fff6e0", "a1": "#ffcf5c", "a2": "#ff8f5c", "a3": "#e64b4b", "paper": "#fff9ec", "dark": True},
    "amber": {"name": "Amber", "bg": "#3b1d0e", "bg2": "#1f0d05", "ink": "#ffeed6", "a1": "#ffb347", "a2": "#ff7043", "a3": "#ffd180", "paper": "#fff6e8", "dark": True},
    "mint": {"name": "Mint", "bg": "#effaf6", "bg2": "#d3f0e5", "ink": "#123c33", "a1": "#2bb3a3", "a2": "#9be3c9", "a3": "#ffb86b", "paper": "#ffffff"},
    "sky": {"name": "Sky", "bg": "#eef5ff", "bg2": "#d6e6fb", "ink": "#172b4d", "a1": "#4c8df6", "a2": "#a8c8fb", "a3": "#f5a65b", "paper": "#ffffff"},
    "sand": {"name": "Sand", "bg": "#faf6ef", "bg2": "#ece2d0", "ink": "#3b3024", "a1": "#b08850", "a2": "#dcc39a", "a3": "#6f9a8d", "paper": "#ffffff"},
    "ink": {"name": "Midnight", "bg": "#1d2433", "bg2": "#0f141f", "ink": "#f3f6fb", "a1": "#7cc4ff", "a2": "#c3a6ff", "a3": "#5fe0c0", "paper": "#ffffff", "dark": True},
}

_ANY_BIRTHDAY = [
    "Wishing you a year full of laughter, good health and everything that makes you happy. Enjoy your day!",
    "Another year older, wiser and more wonderful. I hope today is as special as you are.",
    "May this year bring you new adventures, big dreams that come true, and lots of cake along the way.",
    "Thank you for being you. Have the most beautiful birthday, and a year to match.",
]

OCCASIONS: Dict[str, Dict[str, Any]] = {
    # ------------------------------------------------------------ birthdays and milestones
    "birthday": {
        "group": "milestones", "name": "Birthday", "words": "bday hbd happy birthday born day", "scene": "balloons",
        "symbol": "balloon", "cover": "gift", "palettes": ["sunny", "candy", "bright"], "number": "age",
        "greeting": "Happy birthday, {name}!", "greeting_number": "Happy {nth} birthday, {name}!", "title": "A birthday wish",
        "messages": {
            "any": _ANY_BIRTHDAY,
            "partner": ["Every year with you is my favourite year. Happy birthday, my love. Here's to many more together.",
                        "You make every day brighter, and today is all about you. I love you more than all the cake in the world."],
            "parent": ["Thank you for your love, your patience and everything you've done for me. Happy birthday. I'm so lucky to have you.",
                       "To the one who taught me the most important things: have a wonderful birthday, full of the joy you give us."],
            "child": ["Watching you grow is the greatest joy of my life. Happy birthday, sweetheart. Dream big this year.",
                      "You make us proud every single day. Have the happiest birthday!"],
            "sibling": ["Partner in crime, keeper of secrets, and the best sibling ever. Happy birthday!",
                        "We grew up together and you're still my favourite person to laugh with. Have an amazing day!"],
            "colleague": ["Happy birthday! Thank you for making work a better place. Enjoy your day and take a well-deserved break.",
                          "Wishing you a great birthday and a year full of success, inside and outside the office."],
        },
    },
    "belated_birthday": {
        "group": "milestones", "name": "Belated birthday", "words": "late birthday sorry missed bday", "scene": "balloons",
        "symbol": "balloon", "cover": "gift", "palettes": ["candy", "sunny", "bright"],
        "greeting": "Happy belated birthday, {name}!", "title": "A birthday wish, a little late",
        "messages": {"any": [
            "I'm a little late, but my wishes are just as big. I hope your birthday was wonderful!",
            "The celebration doesn't have to end on one day. Happy belated birthday, and a great year ahead!",
            "Sorry I missed the day. I didn't miss the chance to wish you a fantastic year!",
        ]},
    },
    "first_birthday": {
        "group": "milestones", "name": "First birthday", "words": "1st one year baby first birthday", "scene": "balloons",
        "symbol": "balloon", "cover": "gift", "palettes": ["candy", "bright", "sunny"],
        "greeting": "Happy first birthday, {name}!", "title": "A first birthday wish",
        "messages": {"any": [
            "One whole year of smiles, giggles and tiny adventures. Happy first birthday, little one!",
            "What a wonderful first year! Wishing you a lifetime of love, laughter and discovery.",
            "Happy first birthday! You've brought so much joy to everyone around you.",
        ]},
    },
    "graduation": {
        "group": "milestones", "name": "Graduation", "words": "graduate degree convocation diploma school university", "scene": "balloons",
        "symbol": "cap", "cover": "envelope", "palettes": ["scholar", "bright", "sunny"],
        "greeting": "Congratulations, graduate {name}!", "title": "A graduation wish",
        "messages": {"any": [
            "All those late nights paid off. Congratulations on your graduation. I'm so proud of you!",
            "This is just the beginning. May the next chapter be even greater than you imagine.",
            "You did it! Wishing you every success in whatever comes next.",
        ]},
    },
    # ------------------------------------------------------------ love and family
    "anniversary": {
        "group": "love", "name": "Wedding anniversary", "words": "anniversary married wedding years", "scene": "petals",
        "symbol": "heart", "cover": "heart", "palettes": ["rose", "champagne", "crimson"], "number": "years",
        "greeting": "Happy anniversary, {name}!", "greeting_number": "Happy {nth} anniversary, {name}!", "title": "An anniversary wish",
        "messages": {
            "any": ["Wishing you both another year of love, laughter and growing old together. Happy anniversary!",
                    "Your love is an inspiration to everyone around you. Here's to many more beautiful years.",
                    "May your home always be full of love and your hearts full of joy. Happy anniversary!"],
            "partner": ["Every year with you is a gift. Thank you for loving me the way you do. Happy anniversary, my love.",
                        "If I had to choose again, I'd choose you, every single time. Happy anniversary."],
            "parent": ["Thank you for showing us what love really means. Happy anniversary to the best parents in the world."],
        },
    },
    "relationship_anniversary": {
        "group": "love", "name": "Our anniversary", "words": "together dating relationship love anniversary", "scene": "petals",
        "symbol": "heart", "cover": "heart", "palettes": ["crimson", "rose", "lavender"], "number": "years",
        "greeting": "Happy anniversary, {name}", "greeting_number": "{years} together, {name}", "title": "A wish for our anniversary",
        "messages": {"any": [
            "Another year of you and me. Thank you for every laugh, every hug and every ordinary day that felt special.",
            "Out of all the moments in my life, the ones with you are my favourite. Happy anniversary.",
            "I love you more today than yesterday, and less than tomorrow. Happy anniversary, my love.",
        ]},
    },
    "wedding_wishes": {
        "group": "love", "name": "Wedding wishes", "words": "wedding marriage newlyweds married congratulations nikah", "scene": "petals",
        "symbol": "rings", "cover": "envelope", "palettes": ["champagne", "rose", "lavender"],
        "greeting": "Congratulations, {name}!", "title": "A wedding wish",
        "messages": {"any": [
            "Wishing you a lifetime of love, patience and happiness together. Congratulations on your wedding!",
            "May your marriage be full of laughter, your home full of love, and your hearts always close.",
            "Two hearts, one beautiful journey. Congratulations, and all the best for your life together.",
        ]},
    },
    "engagement": {
        "group": "love", "name": "Engagement", "words": "engaged proposal ring engagement", "scene": "petals",
        "symbol": "rings", "cover": "heart", "palettes": ["rose", "champagne", "lavender"],
        "greeting": "Congratulations on your engagement, {name}!", "title": "An engagement wish",
        "messages": {"any": [
            "What wonderful news! Wishing you both endless love as you start planning your future together.",
            "So happy for you both. May this be the start of a beautiful forever.",
            "Congratulations! Your love story is just getting started, and it's already beautiful.",
        ]},
    },
    "valentines": {
        "group": "love", "name": "Valentine's Day", "words": "valentine love 14 february", "scene": "petals",
        "symbol": "heart", "cover": "heart", "palettes": ["crimson", "rose", "lavender"],
        "greeting": "Happy Valentine's Day, {name}", "title": "A Valentine's wish",
        "messages": {"any": [
            "You make my heart smile every day, not only today. Happy Valentine's Day.",
            "Thank you for being my favourite person. I'm so lucky to have you.",
            "Roses are red, violets are blue, every day is better because of you.",
        ]},
        "dates": [date(2027, 2, 14), date(2028, 2, 14), date(2029, 2, 14)],
    },
    "mothers_day": {
        "group": "love", "name": "Mother's Day", "words": "mother mum mom mama ibu amma mothers day", "scene": "petals",
        "symbol": "flower", "cover": "envelope", "palettes": ["dawn", "rose", "lavender"],
        "greeting": "Happy Mother's Day, {name}", "title": "A Mother's Day wish",
        "messages": {"any": [
            "Thank you for your endless love, your strength and every sacrifice you made for us. Happy Mother's Day.",
            "Everything I am, I owe to you. Wishing you a day as warm as your heart.",
            "To the most caring person I know: today is all about you. Happy Mother's Day!",
        ]},
        "dates": [date(2027, 5, 9), date(2028, 5, 14), date(2029, 5, 13)],
    },
    # ------------------------------------------------------------ festivals, Malaysia and South Asia
    "deepavali": {
        "group": "festivals_asia", "name": "Deepavali", "words": "diwali deepavali festival of lights diya", "scene": "lights",
        "symbol": "diya", "cover": "diya", "palettes": ["diya", "marigold", "temple"],
        "greeting": "Happy Deepavali, {name}!", "title": "A Deepavali wish",
        "messages": {"any": [
            "May the light of the diyas fill your home with joy, peace and prosperity. Happy Deepavali!",
            "Wishing you and your family a bright and sweet Deepavali, full of light, laughter and togetherness.",
            "May this festival of lights bring you new beginnings and happiness that shines all year.",
        ]},
        "dates": [date(2027, 10, 28), date(2028, 10, 17), date(2029, 11, 5)],
    },
    "vesak": {
        "group": "festivals_asia", "name": "Wesak Day", "words": "vesak wesak buddha purnima", "scene": "lights",
        "symbol": "lotus", "cover": "lantern", "palettes": ["lotus", "dawn", "amber"],
        "greeting": "Happy Wesak Day, {name}", "title": "A Wesak Day wish",
        "messages": {"any": [
            "May peace, kindness and wisdom light your path. Wishing you a blessed Wesak Day.",
            "Wishing you and your family a peaceful Wesak, full of calm and compassion.",
            "May the light of this day bring peace to your heart and joy to your home.",
        ]},
        "dates": [date(2027, 5, 20)],
    },
    "mid_autumn": {
        "group": "festivals_asia", "name": "Mid-Autumn Festival", "words": "mooncake lantern festival zhongqiu mid autumn", "scene": "lights",
        "symbol": "lantern", "cover": "lantern", "palettes": ["moon", "amber", "lotus"],
        "greeting": "Happy Mid-Autumn Festival, {name}!", "title": "A Mid-Autumn wish",
        "messages": {"any": [
            "May the full moon bring you and your family togetherness, happiness and sweet mooncakes.",
            "Wishing you a bright and joyful Mid-Autumn Festival under the full moon.",
            "However far apart we are, we share the same moon tonight. Happy Mid-Autumn Festival!",
        ]},
        "dates": [date(2027, 9, 15), date(2028, 10, 3), date(2029, 9, 22)],
    },
    # ------------------------------------------------------------ days
    "childrens_day": {
        "group": "days", "name": "Children's Day", "words": "children kids childrens day", "scene": "balloons",
        "symbol": "balloon", "cover": "gift", "palettes": ["bright", "candy", "sunny"],
        "greeting": "Happy Children's Day, {name}!", "title": "A Children's Day wish",
        "messages": {"any": [
            "Keep dreaming, keep playing and keep being wonderful you. Happy Children's Day!",
            "The world is brighter with your smile in it. Have the most fun day!",
            "Stay curious, kind and full of laughter. Happy Children's Day!",
        ]},
    },
    # ------------------------------------------------------------ work
    "work_anniversary": {
        "group": "work", "name": "Work anniversary", "words": "work anniversary years service company", "scene": "plain",
        "symbol": "star", "cover": "envelope", "palettes": ["sky", "mint", "ink"], "number": "years",
        "greeting": "Happy work anniversary, {name}!", "greeting_number": "{years} with the team, {name}!", "title": "A work anniversary wish",
        "messages": {"any": [
            "Thank you for your hard work, your ideas and the good mood you bring to the team. Happy work anniversary!",
            "Another year of great work. We're lucky to have you with us. Here's to the next one!",
            "Congratulations on your work anniversary. Your dedication makes a real difference.",
        ]},
    },
    "welcome_team": {
        "group": "work", "name": "Welcome to the team", "words": "welcome new joiner onboarding team", "scene": "plain",
        "symbol": "star", "cover": "envelope", "palettes": ["mint", "sky", "sand"],
        "greeting": "Welcome to the team, {name}!", "title": "A welcome wish",
        "messages": {"any": [
            "We're so happy to have you with us. Don't hesitate to ask anything. We're here to help!",
            "Welcome aboard! We can't wait to see the great things we'll do together.",
            "A warm welcome from all of us. Wishing you a great start and lots of success.",
        ]},
    },
    "customer_thanks": {
        "group": "work", "name": "Thank you to a customer", "words": "customer client thanks business appreciation", "scene": "plain",
        "symbol": "star", "cover": "envelope", "palettes": ["sand", "sky", "mint"],
        "greeting": "Thank you, {name}", "title": "A thank-you",
        "messages": {"any": [
            "Thank you for your trust and for choosing us. It's a pleasure to work with you.",
            "Customers like you make what we do worthwhile. We truly appreciate your support.",
            "A big thank you for your business. We look forward to serving you again.",
        ]},
    },
    # ------------------------------------------------------------ anything else
    "wish": {
        "group": "other", "name": "A wish", "words": "other custom anything greeting card", "scene": "plain",
        "symbol": "star", "cover": "envelope", "palettes": ["mint", "lavender", "ink"],
        "greeting": "Dear {name}", "title": "A wish",
        "messages": {"any": [
            "Just a little note to say I'm thinking of you, and wishing you a wonderful day.",
            "Sending you my warmest wishes and a big smile.",
            "I hope this brightens your day as much as you brighten mine.",
        ]},
    },
}

FALLBACK = "wish"           # the occasion of an unknown key


def occasion(key: str) -> Dict[str, Any]:
    return OCCASIONS.get(key) or OCCASIONS[FALLBACK]


def next_date(key: str, today: date) -> Any:
    """The next day this occasion falls on (today counts), or None when it has no dates we know."""
    return next((d for d in OCCASIONS.get(key, {}).get("dates") or [] if d >= today), None)


def picker(today: date) -> List[Dict[str, Any]]:
    """The occasions for the creator, by group, with a "Coming up" group first: the ones in the next 30 days."""
    soon = sorted((n, k) for k in OCCASIONS for n in [next_date(k, today)] if n and (n - today).days <= 30)
    out = []
    if soon:
        out.append({"key": "soon", "name": "Coming up", "items": [k for _, k in soon]})
    for g, name in GROUPS:
        items = [k for k, o in OCCASIONS.items() if o["group"] == g]
        if items:
            out.append({"key": g, "name": name, "items": items})
    return out


def ordinal(n: int) -> str:
    return "%d%s" % (n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))
