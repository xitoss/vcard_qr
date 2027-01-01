"""Wish cards: the occasions and their groups (plan X.5 and X.7).

Adding an occasion is one entry in OCCASIONS: its group, name, search words, symbol (the small picture in the picker,
drawn by js/wish-symbols.js), its designs (keys of wish_designs.DESIGNS: at least 3, the first is its own special
design once it has one), the greeting on the card (the sender can change it), the title of the link preview, and at
least 3 suggested messages ("any", plus optional ones for a relation). "number": "age" or "years" lets the sender
add a number to the greeting (greeting_number, where {nth} is "30th" and {years} "10 years"); "year" is the year a
design shows in big numbers (New Year). "dates": the day a festival falls on, for the years we know (checked once a
year), so the picker can say when it is and put it first.

Saved wish cards keep their occasion's key: never rename a key, and an unknown key shows "A wish".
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

_ANY_BIRTHDAY = [
    "Wishing you a year full of laughter, good health and everything that makes you happy. Enjoy your day!",
    "Another year older, wiser and more wonderful. I hope today is as special as you are.",
    "May this year bring you new adventures, big dreams that come true, and lots of cake along the way.",
    "Thank you for being you. Have the most beautiful birthday, and a year to match.",
]

OCCASIONS: Dict[str, Dict[str, Any]] = {
    # ------------------------------------------------------------ birthdays and milestones
    "birthday": {
        "group": "milestones", "name": "Birthday", "words": "bday hbd happy birthday born day",
        "symbol": "balloon", "number": "age",
        "designs": ["cake", "balloons", "gift"],
        "greeting": "Happy Birthday", "greeting_number": "Happy {nth} Birthday", "title": "A birthday wish",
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
        "group": "milestones", "name": "Belated birthday", "words": "late birthday sorry missed bday",
        "symbol": "balloon",
        "designs": ["balloons", "gift", "golden_frame"],
        "greeting": "Happy Belated Birthday", "title": "A birthday wish, a little late",
        "messages": {"any": [
            "I'm a little late, but my wishes are just as big. I hope your birthday was wonderful!",
            "The celebration doesn't have to end on one day. Happy belated birthday, and a great year ahead!",
            "Sorry I missed the day. I didn't miss the chance to wish you a fantastic year!",
        ]},
    },
    "first_birthday": {
        "group": "milestones", "name": "First birthday", "words": "1st one year baby first birthday",
        "symbol": "balloon",
        "designs": ["balloons", "gift", "golden_frame"],
        "greeting": "Happy 1st Birthday", "title": "A first birthday wish",
        "messages": {"any": [
            "One whole year of smiles, giggles and tiny adventures. Happy first birthday, little one!",
            "What a wonderful first year! Wishing you a lifetime of love, laughter and discovery.",
            "Happy first birthday! You've brought so much joy to everyone around you.",
        ]},
    },
    "graduation": {
        "group": "milestones", "name": "Graduation", "words": "graduate degree convocation diploma school university",
        "symbol": "cap",
        "designs": ["golden_frame", "balloons", "gift"],
        "greeting": "Congratulations, Graduate", "title": "A graduation wish",
        "messages": {"any": [
            "All those late nights paid off. Congratulations on your graduation. I'm so proud of you!",
            "This is just the beginning. May the next chapter be even greater than you imagine.",
            "You did it! Wishing you every success in whatever comes next.",
        ]},
    },
    # ------------------------------------------------------------ love and family
    "anniversary": {
        "group": "love", "name": "Wedding anniversary", "words": "anniversary married wedding years",
        "symbol": "heart", "number": "years",
        "designs": ["golden_frame", "night_sky", "gift"],
        "greeting": "Happy Anniversary", "greeting_number": "Happy {nth} Anniversary", "title": "An anniversary wish",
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
        "group": "love", "name": "Our anniversary", "words": "together dating relationship love anniversary",
        "symbol": "heart", "number": "years",
        "designs": ["night_sky", "golden_frame", "gift"],
        "greeting": "Happy Anniversary", "greeting_number": "{years} Together", "title": "A wish for our anniversary",
        "messages": {"any": [
            "Another year of you and me. Thank you for every laugh, every hug and every ordinary day that felt special.",
            "Out of all the moments in my life, the ones with you are my favourite. Happy anniversary.",
            "I love you more today than yesterday, and less than tomorrow. Happy anniversary, my love.",
        ]},
    },
    "wedding_wishes": {
        "group": "love", "name": "Wedding wishes", "words": "wedding marriage newlyweds married congratulations nikah",
        "symbol": "rings",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Congratulations", "title": "A wedding wish",
        "messages": {"any": [
            "Wishing you a lifetime of love, patience and happiness together. Congratulations on your wedding!",
            "May your marriage be full of laughter, your home full of love, and your hearts always close.",
            "Two hearts, one beautiful journey. Congratulations, and all the best for your life together.",
        ]},
    },
    "engagement": {
        "group": "love", "name": "Engagement", "words": "engaged proposal ring engagement",
        "symbol": "rings",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Congratulations on Your Engagement", "title": "An engagement wish",
        "messages": {"any": [
            "What wonderful news! Wishing you both endless love as you start planning your future together.",
            "So happy for you both. May this be the start of a beautiful forever.",
            "Congratulations! Your love story is just getting started, and it's already beautiful.",
        ]},
    },
    "valentines": {
        "group": "love", "name": "Valentine's Day", "words": "valentine love 14 february",
        "symbol": "heart",
        "designs": ["night_sky", "gift", "golden_frame"],
        "greeting": "Happy Valentine's Day", "title": "A Valentine's wish",
        "messages": {"any": [
            "You make my heart smile every day, not only today. Happy Valentine's Day.",
            "Thank you for being my favourite person. I'm so lucky to have you.",
            "Roses are red, violets are blue, every day is better because of you.",
        ]},
        "dates": [date(2027, 2, 14), date(2028, 2, 14), date(2029, 2, 14)],
    },
    "mothers_day": {
        "group": "love", "name": "Mother's Day", "words": "mother mum mom mama ibu amma mothers day",
        "symbol": "flower",
        "designs": ["gift", "golden_frame", "night_sky"],
        "greeting": "Happy Mother's Day", "title": "A Mother's Day wish",
        "messages": {"any": [
            "Thank you for your endless love, your strength and every sacrifice you made for us. Happy Mother's Day.",
            "Everything I am, I owe to you. Wishing you a day as warm as your heart.",
            "To the most caring person I know: today is all about you. Happy Mother's Day!",
        ]},
        "dates": [date(2027, 5, 9), date(2028, 5, 14), date(2029, 5, 13)],
    },
    # ------------------------------------------------------------ festivals, Malaysia and South Asia
    "deepavali": {
        "group": "festivals_asia", "name": "Deepavali", "words": "diwali deepavali festival of lights diya",
        "symbol": "diya",
        "designs": ["golden_frame", "night_sky", "gift"],
        "greeting": "Happy Deepavali", "title": "A Deepavali wish",
        "messages": {"any": [
            "May the light of the diyas fill your home with joy, peace and prosperity. Happy Deepavali!",
            "Wishing you and your family a bright and sweet Deepavali, full of light, laughter and togetherness.",
            "May this festival of lights bring you new beginnings and happiness that shines all year.",
        ]},
        "dates": [date(2027, 10, 28), date(2028, 10, 17), date(2029, 11, 5)],
    },
    "vesak": {
        "group": "festivals_asia", "name": "Wesak Day", "words": "vesak wesak buddha purnima",
        "symbol": "lotus",
        "designs": ["night_sky", "golden_frame", "gift"],
        "greeting": "Happy Wesak Day", "title": "A Wesak Day wish",
        "messages": {"any": [
            "May peace, kindness and wisdom light your path. Wishing you a blessed Wesak Day.",
            "Wishing you and your family a peaceful Wesak, full of calm and compassion.",
            "May the light of this day bring peace to your heart and joy to your home.",
        ]},
        "dates": [date(2027, 5, 20)],
    },
    "mid_autumn": {
        "group": "festivals_asia", "name": "Mid-Autumn Festival", "words": "mooncake lantern festival zhongqiu mid autumn",
        "symbol": "lantern",
        "designs": ["night_sky", "golden_frame", "gift"],
        "greeting": "Happy Mid-Autumn Festival", "title": "A Mid-Autumn wish",
        "messages": {"any": [
            "May the full moon bring you and your family togetherness, happiness and sweet mooncakes.",
            "Wishing you a bright and joyful Mid-Autumn Festival under the full moon.",
            "However far apart we are, we share the same moon tonight. Happy Mid-Autumn Festival!",
        ]},
        "dates": [date(2027, 9, 15), date(2028, 10, 3), date(2029, 9, 22)],
    },
    "new_year": {
        "group": "festivals_world", "name": "New Year", "words": "new year nye happy new year tahun baru 2027 2028", "symbol": "star",
        "number": "year", "designs": ["new_year", "night_sky", "golden_frame"],
        "greeting": "Happy New Year", "title": "A New Year wish",
        "messages": {
            "any": ["May the new year bring you good health, new beginnings and many happy days.",
                    "Here's to a year of big dreams, small joys and everything in between. Happy New Year!",
                    "Thank you for being part of my year. Wishing you a wonderful one ahead."],
            "colleague": ["Thank you for a great year of working together. Wishing you success and happiness in the new one."],
            "customer": ["Thank you for your trust this year. We wish you a happy, healthy and successful new year."],
        },
        "dates": [date(2027, 1, 1), date(2028, 1, 1), date(2029, 1, 1)],
    },
    # ------------------------------------------------------------ days
    "childrens_day": {
        "group": "days", "name": "Children's Day", "words": "children kids childrens day",
        "symbol": "balloon",
        "designs": ["balloons", "gift", "night_sky"],
        "greeting": "Happy Children's Day", "title": "A Children's Day wish",
        "messages": {"any": [
            "Keep dreaming, keep playing and keep being wonderful you. Happy Children's Day!",
            "The world is brighter with your smile in it. Have the most fun day!",
            "Stay curious, kind and full of laughter. Happy Children's Day!",
        ]},
    },
    # ------------------------------------------------------------ work
    "work_anniversary": {
        "group": "work", "name": "Work anniversary", "words": "work anniversary years service company",
        "symbol": "star", "number": "years",
        "designs": ["golden_frame", "gift", "balloons"],
        "greeting": "Happy Work Anniversary", "greeting_number": "{years} With the Team", "title": "A work anniversary wish",
        "messages": {"any": [
            "Thank you for your hard work, your ideas and the good mood you bring to the team. Happy work anniversary!",
            "Another year of great work. We're lucky to have you with us. Here's to the next one!",
            "Congratulations on your work anniversary. Your dedication makes a real difference.",
        ]},
    },
    "welcome_team": {
        "group": "work", "name": "Welcome to the team", "words": "welcome new joiner onboarding team",
        "symbol": "star",
        "designs": ["balloons", "gift", "golden_frame"],
        "greeting": "Welcome to the Team", "title": "A welcome wish",
        "messages": {"any": [
            "We're so happy to have you with us. Don't hesitate to ask anything. We're here to help!",
            "Welcome aboard! We can't wait to see the great things we'll do together.",
            "A warm welcome from all of us. Wishing you a great start and lots of success.",
        ]},
    },
    "customer_thanks": {
        "group": "work", "name": "Thank you to a customer", "words": "customer client thanks business appreciation",
        "symbol": "star",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Thank You", "title": "A thank-you",
        "messages": {"any": [
            "Thank you for your trust and for choosing us. It's a pleasure to work with you.",
            "Customers like you make what we do worthwhile. We truly appreciate your support.",
            "A big thank you for your business. We look forward to serving you again.",
        ]},
    },
    # ------------------------------------------------------------ anything else
    "wish": {
        "group": "other", "name": "A wish", "words": "other custom anything greeting card",
        "symbol": "star",
        "designs": ["night_sky", "golden_frame", "gift"],
        "greeting": "Warm Wishes", "title": "A wish",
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
