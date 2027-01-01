"""Wish cards: the occasions and their groups (plan X.5 and X.7).

Adding an occasion is one entry in OCCASIONS: its group, name, search words, symbol (the small picture in the picker,
drawn by js/wish-symbols.js), its designs (keys of wish_designs.DESIGNS: at least 3, the first is its own special
design once it has one), the greeting on the card (the sender can change it), the title of the link preview, and at
least 3 suggested messages ("any", plus optional ones for a relation). "number": "age" or "years" lets the sender
add a number to the greeting (greeting_number, where {nth} is "30th" and {years} "10 years"); "year" is the year a
design shows in big numbers (New Year). "serious": True for wishes that get calm designs only (get well, sorry; the sympathy group always does).
"dates": the day a festival falls on, for the years we know (checked once a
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
        "designs": ["balloons", "gift", "soft_paper"],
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
    "retirement": {
        "group": "milestones", "name": "Retirement", "words": "retire retired pension farewell career",
        "symbol": "sun",
        "designs": ["golden_frame", "soft_paper", "gift"],
        "greeting": "Happy Retirement", "title": "A retirement wish",
        "messages": {"any": [
            "After all these years of hard work, it's time to enjoy every day at your own pace. Happy retirement!",
            "Your work made a difference to so many people. Wishing you a retirement full of rest, travel and joy.",
            "No more alarms, only adventures. Congratulations on your retirement!",
        ]},
    },
    "new_job": {
        "group": "milestones", "name": "New job", "words": "new job career position hired offer",
        "symbol": "briefcase",
        "designs": ["golden_frame", "balloons", "gift"],
        "greeting": "Congratulations on Your New Job", "title": "A new job wish",
        "messages": {"any": [
            "Congratulations on your new job! They're lucky to have you. Wishing you a great start.",
            "New place, new people, new chances to shine. All the best in your new role!",
            "You worked hard for this and you deserve it. Go and make it yours!",
        ]},
    },
    "promotion": {
        "group": "milestones", "name": "Promotion", "words": "promotion promoted raise new role",
        "symbol": "trophy",
        "designs": ["golden_frame", "gift", "balloons"],
        "greeting": "Congratulations on Your Promotion", "title": "A promotion wish",
        "messages": {"any": [
            "Well deserved! Congratulations on your promotion. Your hard work has paid off.",
            "Onwards and upwards! Wishing you every success in your new role.",
            "Nobody deserves this more than you. So proud of you. Congratulations!",
        ]},
    },
    "exam_results": {
        "group": "milestones", "name": "Exam results", "words": "exam results spm stpm pass grades school",
        "symbol": "book",
        "designs": ["balloons", "golden_frame", "gift"],
        "greeting": "Well Done on Your Results", "title": "A wish for your results",
        "messages": {"any": [
            "All that studying paid off. Congratulations on your results. We're so proud of you!",
            "Great results for a great student. Keep aiming high!",
            "You did it! Enjoy this moment, you've earned every bit of it.",
        ]},
    },
    "new_home": {
        "group": "milestones", "name": "New home", "words": "new home house move moving housewarming rumah baru",
        "symbol": "house",
        "designs": ["gift", "flowers", "balloons"],
        "greeting": "Happy New Home", "title": "A new home wish",
        "messages": {"any": [
            "Congratulations on your new home! May it be full of love, laughter and happy memories.",
            "New doors, new beginnings. Wishing you joy in every room of your new home.",
            "Home is where your story begins. Here's to many beautiful chapters in your new place.",
        ]},
    },
    "farewell": {
        "group": "milestones", "name": "Farewell", "words": "farewell goodbye leaving moving away bon voyage",
        "symbol": "plane",
        "designs": ["night_sky", "golden_frame", "soft_paper"],
        "greeting": "All the Best", "title": "A farewell wish",
        "messages": {"any": [
            "It won't be the same without you. Wishing you all the best on your next adventure.",
            "Goodbyes are hard, but I'm excited for what's next for you. Keep in touch!",
            "Thank you for all the memories. Good luck, and safe travels wherever life takes you.",
        ]},
    },
    "welcome_back": {
        "group": "milestones", "name": "Welcome back", "words": "welcome back return home again",
        "symbol": "star",
        "designs": ["balloons", "flowers", "gift"],
        "greeting": "Welcome Back", "title": "A welcome back wish",
        "messages": {"any": [
            "We missed you! So happy to have you back.",
            "Welcome back! Things weren't the same without you.",
            "It's great to see you again. Welcome home!",
        ]},
    },
    # ------------------------------------------------------------ love and family
    "anniversary": {
        "group": "love", "name": "Wedding anniversary", "words": "anniversary married wedding years",
        "symbol": "heart", "number": "years",
        "designs": ["golden_frame", "flowers", "night_sky"],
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
        "designs": ["golden_frame", "flowers", "gift"],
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
        "designs": ["flowers", "golden_frame", "gift"],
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
        "designs": ["flowers", "night_sky", "gift"],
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
        "designs": ["flowers", "gift", "golden_frame"],
        "greeting": "Happy Mother's Day", "title": "A Mother's Day wish",
        "messages": {"any": [
            "Thank you for your endless love, your strength and every sacrifice you made for us. Happy Mother's Day.",
            "Everything I am, I owe to you. Wishing you a day as warm as your heart.",
            "To the most caring person I know: today is all about you. Happy Mother's Day!",
        ]},
        "dates": [date(2027, 5, 9), date(2028, 5, 14), date(2029, 5, 13)],
    },
    "new_baby": {
        "group": "love", "name": "New baby", "words": "new baby born newborn arrival birth congratulations",
        "symbol": "rattle",
        "designs": ["soft_paper", "balloons", "flowers"],
        "greeting": "Welcome, Little One", "title": "A new baby wish",
        "messages": {"any": [
            "Congratulations on your beautiful new baby! Wishing your family endless love and lots of sleep.",
            "A tiny new person to love. So happy for you all. Welcome to the world, little one!",
            "May your little one grow up healthy, happy and surrounded by love. Congratulations!",
        ]},
    },
    "baby_shower": {
        "group": "love", "name": "Baby shower", "words": "baby shower expecting pregnancy mum to be",
        "symbol": "rattle",
        "designs": ["balloons", "soft_paper", "gift"],
        "greeting": "Happy Baby Shower", "title": "A baby shower wish",
        "messages": {"any": [
            "Wishing you a happy, healthy pregnancy and a beautiful arrival. You'll be amazing parents!",
            "So excited for you both. The best adventure is about to begin!",
            "Sending love to you and the little one on the way.",
        ]},
    },
    "fathers_day": {
        "group": "love", "name": "Father's Day", "words": "father dad papa abah ayah abba fathers day",
        "symbol": "trophy",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Happy Father's Day", "title": "A Father's Day wish",
        "messages": {"any": [
            "Thank you for your strength, your patience and your love. Happy Father's Day!",
            "Everything good in me, I learned from you. Have a wonderful day, Dad.",
            "To the best dad in the world: today is all about you. Happy Father's Day!",
        ]},
        "dates": [date(2027, 6, 20), date(2028, 6, 18), date(2029, 6, 17)],
    },
    "grandparents_day": {
        "group": "love", "name": "Grandparents' Day", "words": "grandparents grandma grandpa nenek atuk nani dadi",
        "symbol": "heart",
        "designs": ["flowers", "golden_frame", "soft_paper"],
        "greeting": "Happy Grandparents' Day", "title": "A Grandparents' Day wish",
        "messages": {"any": [
            "Thank you for your stories, your hugs and all your love. Happy Grandparents' Day!",
            "You make our family what it is. We love you so much.",
            "Wishing the most wonderful grandparents a day as warm as their hearts.",
        ]},
        "dates": [date(2027, 9, 12), date(2028, 9, 10), date(2029, 9, 9)],
    },
    # ------------------------------------------------------------ kindness
    "thank_you": {
        "group": "kindness", "name": "Thank you", "words": "thank you thanks grateful appreciation terima kasih",
        "symbol": "heart",
        "designs": ["flowers", "golden_frame", "gift"],
        "greeting": "Thank You", "title": "A thank-you",
        "messages": {"any": [
            "Thank you so much. Your kindness means more than you know.",
            "I'm so grateful for you and everything you do. Thank you!",
            "A big thank you from the bottom of my heart.",
        ]},
    },
    "congratulations": {
        "group": "kindness", "name": "Congratulations", "words": "congratulations congrats well done achievement tahniah",
        "symbol": "trophy",
        "designs": ["balloons", "golden_frame", "gift"],
        "greeting": "Congratulations", "title": "A congratulations",
        "messages": {"any": [
            "Congratulations! You worked hard for this and you deserve every bit of it.",
            "What wonderful news! So happy and proud of you.",
            "Here's to your success, and to many more to come!",
        ]},
    },
    "get_well": {
        "group": "kindness", "name": "Get well soon", "words": "get well sick hospital recover recovery health",
        "symbol": "bandage", "serious": True,
        "designs": ["soft_paper", "flowers", "night_sky"],
        "greeting": "Get Well Soon", "title": "A get well wish",
        "messages": {"any": [
            "Sending you warm wishes for a quick and easy recovery. Take all the rest you need.",
            "Thinking of you and hoping you feel better every day.",
            "Rest, heal and take it easy. We're all here for you.",
        ]},
    },
    "thinking_of_you": {
        "group": "kindness", "name": "Thinking of you", "words": "thinking of you care support hug",
        "symbol": "envelope", "serious": True,
        "designs": ["soft_paper", "night_sky", "flowers"],
        "greeting": "Thinking of You", "title": "A note to say I'm thinking of you",
        "messages": {"any": [
            "Just wanted you to know I'm thinking of you, and I'm here whenever you need me.",
            "Sending you a warm hug and lots of love today.",
            "You're in my thoughts. Take care of yourself.",
        ]},
    },
    "sorry": {
        "group": "kindness", "name": "Sorry", "words": "sorry apology apologise forgive maaf",
        "symbol": "heart", "serious": True,
        "designs": ["soft_paper", "flowers", "night_sky"],
        "greeting": "I'm Sorry", "title": "An apology",
        "messages": {"any": [
            "I'm truly sorry. You mean a lot to me, and I hope you can forgive me.",
            "I was wrong, and I'm sorry. I'd love the chance to make it right.",
            "I miss us. I'm sorry for what happened.",
        ]},
    },
    "miss_you": {
        "group": "kindness", "name": "Miss you", "words": "miss you far away distance rindu",
        "symbol": "envelope",
        "designs": ["night_sky", "soft_paper", "flowers"],
        "greeting": "Missing You", "title": "A note to say I miss you",
        "messages": {"any": [
            "Every day I wish you were a little closer. Missing you lots.",
            "However far apart we are, you're always close to my heart.",
            "Can't wait to see you again. Until then, sending all my love.",
        ]},
    },
    "good_luck": {
        "group": "kindness", "name": "Good luck", "words": "good luck best wishes exam interview all the best",
        "symbol": "clover",
        "designs": ["night_sky", "golden_frame", "balloons"],
        "greeting": "Good Luck", "title": "A good luck wish",
        "messages": {"any": [
            "Good luck! You've got this. I believe in you.",
            "Wishing you all the best. Go and show them what you can do!",
            "Fingers crossed for you. You're going to be great!",
        ]},
    },
    "well_done": {
        "group": "kindness", "name": "Well done", "words": "well done great job proud bravo",
        "symbol": "trophy",
        "designs": ["balloons", "gift", "golden_frame"],
        "greeting": "Well Done", "title": "A well done",
        "messages": {"any": [
            "Well done! All your hard work shows. So proud of you.",
            "What a great job. You should be really proud of yourself!",
            "Bravo! Keep it up.",
        ]},
    },
    # ------------------------------------------------------------ sympathy
    "condolences": {
        "group": "sympathy", "name": "Condolences", "words": "condolences sympathy loss passed away death takziah",
        "symbol": "candle", "serious": True,
        "designs": ["soft_paper", "night_sky", "golden_frame"],
        "greeting": "With Deepest Sympathy", "title": "A message of sympathy",
        "messages": {"any": [
            "I'm so sorry for your loss. Sending you strength, comfort and love at this difficult time.",
            "Words can't ease the pain, but please know I'm thinking of you and your family.",
            "May beautiful memories bring you comfort in the days ahead.",
        ]},
    },
    "remembering": {
        "group": "sympathy", "name": "Remembering", "words": "remembering memory memorial anniversary of passing",
        "symbol": "candle", "serious": True,
        "designs": ["night_sky", "soft_paper", "golden_frame"],
        "greeting": "In Loving Memory", "title": "A message of remembrance",
        "messages": {"any": [
            "Remembering a wonderful person today, and sending you love and comfort.",
            "Those we love never truly leave us. Thinking of you today.",
            "May their memory always be a blessing and a source of strength.",
        ]},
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
        "designs": ["soft_paper", "night_sky", "golden_frame"],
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
    "pongal": {
        "group": "festivals_asia", "name": "Pongal", "words": "pongal thai pongal harvest tamil",
        "symbol": "pot",
        "designs": ["golden_frame", "soft_paper", "gift"],
        "greeting": "Happy Pongal", "title": "A Pongal wish",
        "messages": {"any": [
            "May the joy of the harvest fill your home with happiness and plenty. Happy Pongal!",
            "As the pongal overflows, may your life overflow with joy and prosperity.",
            "Wishing you and your family a sweet and bountiful Pongal.",
        ]},
        "dates": [date(2027, 1, 15), date(2028, 1, 15), date(2029, 1, 14)],
    },
    "thaipusam": {
        "group": "festivals_asia", "name": "Thaipusam", "words": "thaipusam kavadi tamil",
        "symbol": "feather",
        "designs": ["golden_frame", "soft_paper", "night_sky"],
        "greeting": "Happy Thaipusam", "title": "A Thaipusam wish",
        "messages": {"any": [
            "Wishing you strength, peace and blessings this Thaipusam.",
            "May this Thaipusam bring you courage, faith and happiness.",
            "Warm wishes to you and your family on Thaipusam.",
        ]},
    },
    "hari_raya": {
        "group": "festivals_asia", "name": "Hari Raya Aidilfitri (Eid al-Fitr)", "words": "hari raya aidilfitri eid mubarak lebaran eid al fitr selamat",
        "symbol": "crescent",
        "designs": ["golden_frame", "night_sky", "gift"],
        "greeting": "Selamat Hari Raya", "title": "A Hari Raya wish",
        "messages": {"any": [
            "Selamat Hari Raya Aidilfitri, maaf zahir dan batin. May this Raya bring you joy and togetherness.",
            "Eid Mubarak! Wishing you and your family peace, happiness and many blessings.",
            "May this Eid fill your home with love, laughter and good food. Selamat Hari Raya!",
        ]},
        "dates": [date(2027, 3, 10)],
    },
    "hari_raya_haji": {
        "group": "festivals_asia", "name": "Hari Raya Haji (Eid al-Adha)", "words": "hari raya haji aidiladha eid al adha korban qurban bakrid",
        "symbol": "crescent",
        "designs": ["golden_frame", "night_sky", "soft_paper"],
        "greeting": "Selamat Hari Raya Aidiladha", "title": "A Hari Raya Haji wish",
        "messages": {"any": [
            "Selamat Hari Raya Aidiladha! May this day bring you peace, gratitude and togetherness.",
            "Eid al-Adha Mubarak! Wishing you and your loved ones many blessings.",
            "May your sacrifices be accepted and your prayers answered. Eid Mubarak!",
        ]},
        "dates": [date(2027, 5, 17)],
    },
    "ramadan": {
        "group": "festivals_asia", "name": "Ramadan Kareem", "words": "ramadan ramadhan puasa fasting kareem mubarak",
        "symbol": "crescent",
        "designs": ["night_sky", "golden_frame", "soft_paper"],
        "greeting": "Ramadan Kareem", "title": "A Ramadan wish",
        "messages": {"any": [
            "Ramadan Kareem! May this holy month bring you peace, patience and many blessings.",
            "Wishing you a blessed Ramadan, full of reflection and kindness.",
            "May your fasting be easy and your prayers be answered. Ramadan Mubarak!",
        ]},
    },
    "maal_hijrah": {
        "group": "festivals_asia", "name": "Maal Hijrah (Islamic New Year)", "words": "maal hijrah awal muharram islamic new year hijri",
        "symbol": "crescent",
        "designs": ["night_sky", "golden_frame", "soft_paper"],
        "greeting": "Salam Maal Hijrah", "title": "A Maal Hijrah wish",
        "messages": {"any": [
            "Salam Maal Hijrah! May the new year bring you peace, health and blessings.",
            "Wishing you a new year of hope, faith and new beginnings.",
            "May this Hijri year be full of kindness and happiness for you and your family.",
        ]},
        "dates": [date(2027, 6, 6)],
    },
    "jumma_mubarak": {
        "group": "festivals_asia", "name": "Jumma Mubarak", "words": "jumma jummah friday mubarak",
        "symbol": "crescent",
        "designs": ["night_sky", "golden_frame", "soft_paper"],
        "greeting": "Jumma Mubarak", "title": "A Jumma Mubarak wish",
        "messages": {"any": [
            "Jumma Mubarak! May this blessed Friday bring you peace and happiness.",
            "Wishing you a calm and blessed Friday with your loved ones.",
            "May your prayers today be answered. Jumma Mubarak!",
        ]},
    },
    "chinese_new_year": {
        "group": "festivals_asia", "name": "Chinese New Year", "words": "chinese new year cny gong xi fa cai kong hei imlek spring festival",
        "symbol": "orange",
        "designs": ["gift", "golden_frame", "balloons"],
        "greeting": "Gong Xi Fa Cai", "title": "A Chinese New Year wish",
        "messages": {"any": [
            "Gong Xi Fa Cai! Wishing you good health, happiness and prosperity in the new year.",
            "May the new year bring you luck, joy and abundance. Happy Chinese New Year!",
            "Wishing you and your family a wonderful reunion and a year of success.",
        ]},
        "dates": [date(2027, 2, 6), date(2028, 1, 26), date(2029, 2, 13)],
    },
    "christmas": {
        "group": "festivals_asia", "name": "Christmas", "words": "christmas xmas merry christmas holidays",
        "symbol": "tree",
        "designs": ["night_sky", "gift", "golden_frame"],
        "greeting": "Merry Christmas", "title": "A Christmas wish",
        "messages": {"any": [
            "Merry Christmas! Wishing you a season full of warmth, love and joy.",
            "May your Christmas be merry and bright, and your new year full of happiness.",
            "Sending love and good cheer to you and your family this Christmas.",
        ]},
        "dates": [date(2027, 12, 25), date(2028, 12, 25), date(2029, 12, 25)],
    },
    "gawai": {
        "group": "festivals_asia", "name": "Gawai Dayak", "words": "gawai dayak sarawak harvest selamat hari gawai",
        "symbol": "sheaf",
        "designs": ["golden_frame", "gift", "soft_paper"],
        "greeting": "Selamat Hari Gawai", "title": "A Gawai wish",
        "messages": {"any": [
            "Selamat Hari Gawai! Gayu guru, gerai nyamai. Wishing you health and a plentiful harvest.",
            "May this Gawai bring joy, togetherness and good fortune to your family.",
            "Happy Gawai Dayak! Enjoy the celebration with the people you love.",
        ]},
        "dates": [date(2027, 6, 1), date(2028, 6, 1), date(2029, 6, 1)],
    },
    "kaamatan": {
        "group": "festivals_asia", "name": "Kaamatan", "words": "kaamatan sabah harvest kotobian tadau",
        "symbol": "sheaf",
        "designs": ["golden_frame", "gift", "soft_paper"],
        "greeting": "Happy Kaamatan", "title": "A Kaamatan wish",
        "messages": {"any": [
            "Kotobian Tadau Tagazo do Kaamatan! Wishing you a joyful harvest festival.",
            "May the harvest bring you plenty, and the celebration bring you joy.",
            "Happy Kaamatan to you and your family!",
        ]},
        "dates": [date(2027, 5, 30), date(2028, 5, 30), date(2029, 5, 30)],
    },
    "holi": {
        "group": "festivals_asia", "name": "Holi", "words": "holi colours festival of colours",
        "symbol": "splash",
        "designs": ["balloons", "gift", "golden_frame"],
        "greeting": "Happy Holi", "title": "A Holi wish",
        "messages": {"any": [
            "Happy Holi! May your life be as bright and colourful as the festival.",
            "Wishing you a Holi full of colour, laughter and sweet treats.",
            "Let the colours of Holi bring joy and love into your life.",
        ]},
        "dates": [date(2027, 3, 22)],
    },
    "raksha_bandhan": {
        "group": "festivals_asia", "name": "Raksha Bandhan", "words": "raksha bandhan rakhi brother sister",
        "symbol": "hands",
        "designs": ["gift", "golden_frame", "flowers"],
        "greeting": "Happy Raksha Bandhan", "title": "A Raksha Bandhan wish",
        "messages": {"any": [
            "Happy Raksha Bandhan! Thank you for always being there for me.",
            "No matter how far apart we are, our bond stays strong. Happy Rakhi!",
            "To my forever protector and friend: Happy Raksha Bandhan!",
        ]},
        "dates": [date(2027, 8, 17)],
    },
    "onam": {
        "group": "festivals_asia", "name": "Onam", "words": "onam kerala thiruvonam pookalam",
        "symbol": "flower",
        "designs": ["flowers", "golden_frame", "gift"],
        "greeting": "Happy Onam", "title": "An Onam wish",
        "messages": {"any": [
            "Happy Onam! May this festival bring you prosperity, joy and a table full of good food.",
            "Wishing you and your family a colourful and happy Onam.",
            "May the spirit of Onam fill your home with happiness.",
        ]},
        "dates": [date(2027, 9, 12)],
    },
    "vaisakhi": {
        "group": "festivals_asia", "name": "Vaisakhi", "words": "vaisakhi baisakhi harvest punjabi sikh new year",
        "symbol": "sheaf",
        "designs": ["golden_frame", "gift", "balloons"],
        "greeting": "Happy Vaisakhi", "title": "A Vaisakhi wish",
        "messages": {"any": [
            "Happy Vaisakhi! Wishing you a bright harvest and a year full of happiness.",
            "May this Vaisakhi bring joy, prosperity and good health to your family.",
            "Warm wishes to you on Vaisakhi. Enjoy the celebrations!",
        ]},
        "dates": [date(2027, 4, 14)],
    },
    "navratri": {
        "group": "festivals_asia", "name": "Navratri", "words": "navratri garba dandiya nine nights",
        "symbol": "sticks",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Happy Navratri", "title": "A Navratri wish",
        "messages": {"any": [
            "Happy Navratri! May these nine nights bring you joy, strength and happiness.",
            "Wishing you a Navratri full of music, dance and celebration.",
            "May this festival fill your life with light and positivity.",
        ]},
    },
    "durga_puja": {
        "group": "festivals_asia", "name": "Durga Puja", "words": "durga puja pujo bengali sharodiya",
        "symbol": "drum",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Shubho Durga Puja", "title": "A Durga Puja wish",
        "messages": {"any": [
            "Shubho Durga Puja! Wishing you joy, strength and happiness this festive season.",
            "May this Puja bring you and your family peace and prosperity.",
            "Wishing you a Pujo full of good food, good company and celebration.",
        ]},
        "dates": [date(2027, 10, 5)],
    },
    "pohela_boishakh": {
        "group": "festivals_asia", "name": "Pohela Boishakh", "words": "pohela boishakh bengali new year shubho noboborsho bangla",
        "symbol": "sun",
        "designs": ["golden_frame", "flowers", "gift"],
        "greeting": "Shubho Noboborsho", "title": "A Bengali New Year wish",
        "messages": {"any": [
            "Shubho Noboborsho! May the new year bring you happiness, health and success.",
            "Wishing you a colourful and joyful Pohela Boishakh.",
            "May this Bengali new year be full of new hopes and beautiful moments.",
        ]},
        "dates": [date(2027, 4, 14), date(2028, 4, 14), date(2029, 4, 14)],
    },
    "ugadi": {
        "group": "festivals_asia", "name": "Ugadi / Gudi Padwa", "words": "ugadi gudi padwa telugu kannada marathi new year",
        "symbol": "sprout",
        "designs": ["golden_frame", "flowers", "gift"],
        "greeting": "Happy Ugadi", "title": "An Ugadi wish",
        "messages": {"any": [
            "Happy Ugadi! May the new year bring you sweetness, health and prosperity.",
            "Wishing you a new year full of new beginnings and happy moments.",
            "May this Ugadi and Gudi Padwa bring joy to you and your family.",
        ]},
        "dates": [date(2027, 4, 7)],
    },
    "lohri": {
        "group": "festivals_asia", "name": "Lohri", "words": "lohri bonfire punjabi harvest",
        "symbol": "fire",
        "designs": ["night_sky", "golden_frame", "gift"],
        "greeting": "Happy Lohri", "title": "A Lohri wish",
        "messages": {"any": [
            "Happy Lohri! May the bonfire bring warmth, joy and good fortune to your home.",
            "Wishing you a Lohri full of music, dance and sweet treats.",
            "May this harvest festival bring you happiness and prosperity.",
        ]},
        "dates": [date(2027, 1, 13), date(2028, 1, 13), date(2029, 1, 13)],
    },
    "puthandu": {
        "group": "festivals_asia", "name": "Tamil New Year (Puthandu)", "words": "puthandu tamil new year varusha pirappu",
        "symbol": "sun",
        "designs": ["golden_frame", "flowers", "gift"],
        "greeting": "Puthandu Vazhthukal", "title": "A Tamil New Year wish",
        "messages": {"any": [
            "Happy Tamil New Year! May this year bring you health, wealth and happiness.",
            "Wishing you and your family a bright and prosperous Puthandu.",
            "May the new year be full of new hopes and sweet moments.",
        ]},
        "dates": [date(2027, 4, 14), date(2028, 4, 14), date(2029, 4, 14)],
    },
    "songkran": {
        "group": "festivals_asia", "name": "Songkran", "words": "songkran thai new year water festival",
        "symbol": "splash",
        "designs": ["balloons", "gift", "golden_frame"],
        "greeting": "Happy Songkran", "title": "A Songkran wish",
        "messages": {"any": [
            "Happy Songkran! May the new year wash away your worries and bring you joy.",
            "Wishing you a fresh, fun and happy Thai New Year.",
            "Sawasdee Pee Mai! Wishing you luck and happiness in the new year.",
        ]},
        "dates": [date(2027, 4, 13), date(2028, 4, 13), date(2029, 4, 13)],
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
    "easter": {
        "group": "festivals_world", "name": "Easter", "words": "easter spring eggs",
        "symbol": "egg",
        "designs": ["flowers", "soft_paper", "balloons"],
        "greeting": "Happy Easter", "title": "An Easter wish",
        "messages": {"any": [
            "Happy Easter! Wishing you a season of hope, joy and new beginnings.",
            "May your Easter be full of sunshine, chocolate and the people you love.",
            "Warm wishes to you and your family this Easter.",
        ]},
        "dates": [date(2027, 3, 28), date(2028, 4, 16), date(2029, 4, 1)],
    },
    "hanukkah": {
        "group": "festivals_world", "name": "Hanukkah", "words": "hanukkah chanukah festival of lights menorah",
        "symbol": "menorah",
        "designs": ["night_sky", "golden_frame", "gift"],
        "greeting": "Happy Hanukkah", "title": "A Hanukkah wish",
        "messages": {"any": [
            "Happy Hanukkah! May the lights of the menorah fill your home with warmth and joy.",
            "Wishing you eight nights of light, love and celebration.",
            "May this Hanukkah bring you peace and happiness.",
        ]},
        "dates": [date(2027, 12, 24), date(2028, 12, 12), date(2029, 12, 1)],
    },
    "rosh_hashanah": {
        "group": "festivals_world", "name": "Rosh Hashanah", "words": "rosh hashanah jewish new year shana tova",
        "symbol": "apple",
        "designs": ["golden_frame", "soft_paper", "gift"],
        "greeting": "Shana Tova", "title": "A Rosh Hashanah wish",
        "messages": {"any": [
            "Shana Tova! Wishing you a sweet new year full of health and happiness.",
            "May the new year bring you peace, joy and many blessings.",
            "Wishing you and your family a good and sweet year.",
        ]},
        "dates": [date(2027, 10, 2), date(2028, 9, 21), date(2029, 9, 10)],
    },
    "nowruz": {
        "group": "festivals_world", "name": "Nowruz", "words": "nowruz norooz persian new year spring",
        "symbol": "sprout",
        "designs": ["flowers", "golden_frame", "gift"],
        "greeting": "Happy Nowruz", "title": "A Nowruz wish",
        "messages": {"any": [
            "Nowruz Mobarak! May the new year bring you happiness, health and new beginnings.",
            "Wishing you a fresh, joyful spring and a wonderful new year.",
            "May this Nowruz fill your home with light and your heart with joy.",
        ]},
        "dates": [date(2027, 3, 21), date(2028, 3, 20), date(2029, 3, 20)],
    },
    "lunar_new_year": {
        "group": "festivals_world", "name": "Lunar New Year", "words": "lunar new year seollal tet spring festival",
        "symbol": "lantern",
        "designs": ["gift", "golden_frame", "night_sky"],
        "greeting": "Happy Lunar New Year", "title": "A Lunar New Year wish",
        "messages": {"any": [
            "Happy Lunar New Year! Wishing you health, happiness and good fortune.",
            "May the new year bring you luck, love and many reasons to smile.",
            "Wishing you and your family a joyful reunion and a wonderful year ahead.",
        ]},
        "dates": [date(2027, 2, 6), date(2028, 1, 26), date(2029, 2, 13)],
    },
    "thanksgiving": {
        "group": "festivals_world", "name": "Thanksgiving", "words": "thanksgiving grateful thankful turkey",
        "symbol": "leaf",
        "designs": ["golden_frame", "soft_paper", "gift"],
        "greeting": "Happy Thanksgiving", "title": "A Thanksgiving wish",
        "messages": {"any": [
            "Happy Thanksgiving! I'm so grateful for you.",
            "Wishing you a warm and happy Thanksgiving with the people you love.",
            "May your table be full and your heart be thankful. Happy Thanksgiving!",
        ]},
        "dates": [date(2027, 11, 25), date(2028, 11, 23), date(2029, 11, 22)],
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
    "merdeka": {
        "group": "days", "name": "Merdeka Day", "words": "merdeka hari kebangsaan national day malaysia 31 august",
        "symbol": "flag",
        "designs": ["golden_frame", "balloons", "gift"],
        "greeting": "Selamat Hari Merdeka", "title": "A Merdeka Day wish",
        "messages": {"any": [
            "Selamat Hari Merdeka! Proud to celebrate our beautiful country together.",
            "Happy National Day! Wishing Malaysia and all of us peace, unity and success.",
            "Merdeka! May our country keep growing stronger together.",
        ]},
        "dates": [date(2027, 8, 31), date(2028, 8, 31), date(2029, 8, 31)],
    },
    "malaysia_day": {
        "group": "days", "name": "Malaysia Day", "words": "malaysia day hari malaysia 16 september",
        "symbol": "flag",
        "designs": ["golden_frame", "balloons", "gift"],
        "greeting": "Selamat Hari Malaysia", "title": "A Malaysia Day wish",
        "messages": {"any": [
            "Selamat Hari Malaysia! Celebrating the unity of our people.",
            "Happy Malaysia Day! Many cultures, one family.",
            "Wishing everyone a proud and joyful Malaysia Day.",
        ]},
        "dates": [date(2027, 9, 16), date(2028, 9, 16), date(2029, 9, 16)],
    },
    "independence_day": {
        "group": "days", "name": "Independence Day", "words": "independence day national day freedom country",
        "symbol": "flag",
        "designs": ["golden_frame", "balloons", "night_sky"],
        "greeting": "Happy Independence Day", "title": "An Independence Day wish",
        "messages": {"any": [
            "Happy Independence Day! Proud to celebrate our country with you.",
            "Wishing our nation peace, unity and a bright future.",
            "Celebrating freedom, and everyone who made it possible.",
        ]},
    },
    "teachers_day": {
        "group": "days", "name": "Teachers' Day", "words": "teachers day hari guru teacher cikgu",
        "symbol": "book",
        "designs": ["golden_frame", "flowers", "gift"],
        "greeting": "Happy Teachers' Day", "title": "A Teachers' Day wish",
        "messages": {"any": [
            "Thank you for your patience, your guidance and for believing in me. Happy Teachers' Day!",
            "A good teacher changes lives. Thank you for changing mine.",
            "Thank you for everything you taught me, in class and beyond.",
        ]},
        "dates": [date(2027, 5, 16), date(2028, 5, 16), date(2029, 5, 16)],
    },
    "womens_day": {
        "group": "days", "name": "Women's Day", "words": "womens day international women 8 march",
        "symbol": "flower",
        "designs": ["flowers", "golden_frame", "gift"],
        "greeting": "Happy Women's Day", "title": "A Women's Day wish",
        "messages": {"any": [
            "Happy Women's Day! Thank you for your strength, kindness and everything you do.",
            "Celebrating you today and every day.",
            "Here's to strong women: may we know them, may we be them, may we raise them.",
        ]},
        "dates": [date(2027, 3, 8), date(2028, 3, 8), date(2029, 3, 8)],
    },
    "mens_day": {
        "group": "days", "name": "Men's Day", "words": "mens day international men 19 november",
        "symbol": "star",
        "designs": ["golden_frame", "gift", "night_sky"],
        "greeting": "Happy Men's Day", "title": "A Men's Day wish",
        "messages": {"any": [
            "Happy Men's Day! Thank you for your care, your strength and your support.",
            "Celebrating the good men in our lives today.",
            "Wishing you a great Men's Day. You deserve to be appreciated.",
        ]},
        "dates": [date(2027, 11, 19), date(2028, 11, 19), date(2029, 11, 19)],
    },
    "labour_day": {
        "group": "days", "name": "Labour Day", "words": "labour day workers day 1 may hari pekerja",
        "symbol": "briefcase",
        "designs": ["golden_frame", "gift", "balloons"],
        "greeting": "Happy Labour Day", "title": "A Labour Day wish",
        "messages": {"any": [
            "Happy Labour Day! Thank you for all your hard work. Enjoy a well-earned rest.",
            "Celebrating everyone who works to make the world better.",
            "Take a break today. You deserve it!",
        ]},
        "dates": [date(2027, 5, 1), date(2028, 5, 1), date(2029, 5, 1)],
    },
    "friendship_day": {
        "group": "days", "name": "Friendship Day", "words": "friendship day friends best friend bff",
        "symbol": "hands",
        "designs": ["balloons", "flowers", "gift"],
        "greeting": "Happy Friendship Day", "title": "A Friendship Day wish",
        "messages": {"any": [
            "Happy Friendship Day! Thank you for always being there for me.",
            "Friends like you are rare. I'm so lucky to have you.",
            "Here's to all our memories, and to many more to come.",
        ]},
        "dates": [date(2027, 7, 30), date(2028, 7, 30), date(2029, 7, 30)],
    },
    "doctors_day": {
        "group": "days", "name": "Doctors' Day", "words": "doctors day doctor physician thank you",
        "symbol": "pulse",
        "designs": ["golden_frame", "soft_paper", "gift"],
        "greeting": "Happy Doctors' Day", "title": "A Doctors' Day wish",
        "messages": {"any": [
            "Happy Doctors' Day! Thank you for your care, your skill and your long hours.",
            "Thank you for taking care of us. You make a difference every day.",
            "With gratitude for everything you do for your patients.",
        ]},
    },
    "nurses_day": {
        "group": "days", "name": "Nurses' Day", "words": "nurses day nurse thank you 12 may",
        "symbol": "pulse",
        "designs": ["flowers", "golden_frame", "soft_paper"],
        "greeting": "Happy Nurses' Day", "title": "A Nurses' Day wish",
        "messages": {"any": [
            "Happy Nurses' Day! Thank you for your kindness, care and strength.",
            "You make hard days easier for so many people. Thank you.",
            "With gratitude for everything you do, every single shift.",
        ]},
        "dates": [date(2027, 5, 12), date(2028, 5, 12), date(2029, 5, 12)],
    },
    "bosses_day": {
        "group": "days", "name": "Boss's Day", "words": "boss day manager thank you",
        "symbol": "trophy",
        "designs": ["golden_frame", "gift", "soft_paper"],
        "greeting": "Happy Boss's Day", "title": "A Boss's Day wish",
        "messages": {"any": [
            "Happy Boss's Day! Thank you for your guidance and support.",
            "Thank you for being a leader we're happy to follow.",
            "We appreciate everything you do for the team.",
        ]},
        "dates": [date(2027, 10, 16), date(2028, 10, 16), date(2029, 10, 16)],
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
        "designs": ["golden_frame", "soft_paper", "gift"],
        "greeting": "Thank You", "title": "A thank-you",
        "messages": {"any": [
            "Thank you for your trust and for choosing us. It's a pleasure to work with you.",
            "Customers like you make what we do worthwhile. We truly appreciate your support.",
            "A big thank you for your business. We look forward to serving you again.",
        ]},
    },
    "seasons_greetings": {
        "group": "work", "name": "Season's greetings", "words": "seasons greetings business holidays year end clients",
        "symbol": "gift",
        "designs": ["golden_frame", "night_sky", "gift"],
        "greeting": "Season's Greetings", "title": "Season's greetings",
        "messages": {"any": [
            "Season's greetings! Thank you for a wonderful year together. Wishing you joy and success in the new one.",
            "Warm wishes for the holiday season and a happy new year from all of us.",
            "Thank you for your trust and support this year. We look forward to the next one.",
        ]},
    },
    "happy_holidays": {
        "group": "work", "name": "Happy holidays", "words": "happy holidays holiday season break",
        "symbol": "star",
        "designs": ["night_sky", "gift", "golden_frame"],
        "greeting": "Happy Holidays", "title": "A holiday wish",
        "messages": {"any": [
            "Happy holidays! Wishing you a restful break and a great year ahead.",
            "May your holidays be full of warmth, rest and good company.",
            "Enjoy the holidays, you've earned them!",
        ]},
    },
    "grand_opening": {
        "group": "work", "name": "Grand opening", "words": "grand opening new business shop launch store",
        "symbol": "seal",
        "designs": ["golden_frame", "balloons", "gift"],
        "greeting": "Congratulations on Your Grand Opening", "title": "A grand opening wish",
        "messages": {"any": [
            "Congratulations on your grand opening! Wishing you lots of happy customers and great success.",
            "A new chapter begins. May your business grow and thrive.",
            "So proud of you for making it happen. All the best with your new business!",
        ]},
    },
    "company_anniversary": {
        "group": "work", "name": "Company anniversary", "words": "company business anniversary years established",
        "symbol": "seal", "number": "years",
        "designs": ["golden_frame", "gift", "balloons"],
        "greeting": "Happy Anniversary", "greeting_number": "{years} of Success", "title": "A company anniversary wish",
        "messages": {"any": [
            "Congratulations on another successful year! Here's to many more.",
            "Thank you to everyone who made this journey possible. Happy anniversary!",
            "Wishing you continued growth and success in the years ahead.",
        ]},
    },
    # ------------------------------------------------------------ anything else
    "wish": {
        "group": "other", "name": "A wish", "words": "other custom anything greeting card",
        "symbol": "star",
        "designs": ["night_sky", "flowers", "soft_paper"],
        "greeting": "Warm Wishes", "title": "A wish",
        "messages": {"any": [
            "Just a little note to say I'm thinking of you, and wishing you a wonderful day.",
            "Sending you my warmest wishes and a big smile.",
            "I hope this brightens your day as much as you brighten mine.",
        ]},
    },
    "good_morning": {
        "group": "other", "name": "Good morning", "words": "good morning selamat pagi morning",
        "symbol": "sun",
        "designs": ["soft_paper", "flowers", "balloons"],
        "greeting": "Good Morning", "title": "A good morning wish",
        "messages": {"any": [
            "Good morning! I hope today is kind to you.",
            "Rise and shine! Wishing you a bright and beautiful day.",
            "A new day, a fresh start. Have a wonderful morning!",
        ]},
    },
    "good_night": {
        "group": "other", "name": "Good night", "words": "good night selamat malam sweet dreams",
        "symbol": "star",
        "designs": ["night_sky", "soft_paper", "golden_frame"],
        "greeting": "Good Night", "title": "A good night wish",
        "messages": {"any": [
            "Good night! Sleep well and sweet dreams.",
            "Rest well, tomorrow is a new day. Good night!",
            "Sending you a peaceful night and sweet dreams.",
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
