"""Jobs and characters of the alive profile (plan W.2). Data only, no database table.

A job is one line that points to a character. A character is an outfit, a prop and its group's
signature move, so adding a job never needs a new 3D model. The 16 profession ids of normal profiles
(professions.py) are reused as group ids; the new groups live only here, so normal profiles,
their drawings and visiting cards don't change.

Only the characters in BUILT exist in 3D so far. A job whose character isn't built yet shows its
group's default character, or General (resolve()).
"""

import re
from typing import Dict, List, Optional, Tuple

# id -> (name, signature move)
GROUPS: Dict[str, Tuple[str, str]] = {
    "general": ("General", "Waves"),
    "business": ("Business & corporate", "Handshake toward the visitor"),
    "technology": ("Technology & coding", "Types or taps on the prop"),
    "finance": ("Finance & accounting", "Points at a rising chart"),
    "legal": ("Legal", "Opens the book or uses the prop"),
    "healthcare": ("Healthcare & medical", "Checks the prop and nods"),
    "education": ("Education & training", "Points at a small board"),
    "engineering": ("Engineering & construction", "Shows the prop to the visitor"),
    "realestate": ("Real estate & property", "Holds out the prop"),
    "sales": ("Sales & marketing", "Gives a thumbs up"),
    "creative": ("Creative & design", "Sketches in the air"),
    "photography": ("Photography & media", "Aims the prop"),
    "music": ("Music & entertainment", "Short performance, no sound"),
    "sports": ("Sports & games", "Plays with the prop"),
    "food": ("Food & hospitality", "Flips the pan or serves the prop"),
    "agriculture": ("Agriculture & farming", "Lifts the prop"),
    "students": ("Students", "Raises a hand"),
    "gaming": ("Gaming & content creation", "Plays, then celebrates a win"),
    "trades": ("Trades & repair", "Uses the tool, then thumbs up"),
    "logistics": ("Transport & logistics", "Turns the wheel or hands over the prop"),
    "beauty": ("Beauty & personal care", "Uses the prop with a flourish"),
    "shops": ("Shops & small business", "Turns the sign or shows the parcel"),
    "public": ("Public service & safety", "Salutes"),
    "science": ("Science & research", "Looks closely at the prop"),
    "travel": ("Travel & tourism", "Shows the way"),
    "community": ("Community & faith", "Hand on heart"),
    "home": ("Home & personal life", "Friendly nod while showing the prop"),
}

OUTFITS = ("suit", "smart", "casual", "coat", "hivis", "sport", "chef", "overalls", "uniform", "apron")

# id -> (name, group, outfit, prop). The first character of each group is its default.
CHARACTERS: Dict[str, Tuple[str, str, str, str]] = {
    "general": ("General", "general", "smart", "none"),
    "manager": ("Manager", "business", "suit", "briefcase"),
    "founder": ("Founder", "business", "smart", "tablet"),
    "admin_hr": ("Admin / HR", "business", "smart", "clipboard"),
    "developer": ("Developer", "technology", "casual", "laptop"),
    "hacker": ("Ethical hacker", "technology", "casual", "laptop with shield"),
    "data_ai": ("Data / AI", "technology", "smart", "chart screen"),
    "it_support": ("IT support", "technology", "casual", "network cable"),
    "accountant": ("Accountant", "finance", "suit", "calculator"),
    "banker": ("Banker / insurance", "finance", "suit", "folder"),
    "lawyer": ("Lawyer", "legal", "suit", "law book"),
    "judge": ("Judge", "legal", "suit", "gavel"),
    "notary": ("Notary", "legal", "suit", "stamp"),
    "doctor": ("Doctor", "healthcare", "coat", "stethoscope and clipboard"),
    "nurse": ("Nurse", "healthcare", "uniform", "clipboard"),
    "dentist": ("Dentist", "healthcare", "coat", "tooth model"),
    "pharmacist": ("Pharmacist", "healthcare", "coat", "medicine bottle"),
    "vet": ("Vet", "healthcare", "coat", "pet carrier"),
    "therapist": ("Therapist", "healthcare", "smart", "notebook"),
    "teacher": ("Teacher", "education", "smart", "pointer"),
    "tutor": ("Tutor", "education", "casual", "book"),
    "lecturer": ("Lecturer", "education", "suit", "small board"),
    "trainer": ("Trainer", "education", "smart", "marker"),
    "engineer": ("Engineer", "engineering", "hivis", "blueprint"),
    "architect": ("Architect", "engineering", "smart", "scale model"),
    "factory_worker": ("Factory worker", "engineering", "hivis", "wrench"),
    "agent": ("Property agent", "realestate", "suit", "house keys"),
    "interior": ("Interior designer", "realestate", "smart", "colour samples"),
    "salesperson": ("Salesperson", "sales", "suit", "phone"),
    "marketer": ("Marketer", "sales", "smart", "megaphone"),
    "designer": ("Designer", "creative", "casual", "drawing tablet"),
    "artist": ("Artist", "creative", "apron", "brush"),
    "writer": ("Writer", "creative", "smart", "notebook"),
    "tailor": ("Fashion / tailor", "creative", "smart", "tape measure"),
    "photographer": ("Photographer", "photography", "casual", "camera"),
    "videographer": ("Videographer", "photography", "casual", "video camera"),
    "journalist": ("Journalist", "photography", "smart", "microphone"),
    "guitarist": ("Guitarist", "music", "casual", "guitar"),
    "singer": ("Singer", "music", "smart", "microphone"),
    "dj": ("DJ", "music", "casual", "headphones"),
    "performer": ("Actor / dancer", "music", "casual", "spotlight"),
    "footballer": ("Football player", "sports", "sport", "football"),
    "cricketer": ("Cricketer", "sports", "sport", "bat"),
    "badminton": ("Badminton player", "sports", "sport", "racket"),
    "gym_coach": ("Gym coach", "sports", "sport", "dumbbell"),
    "martial_artist": ("Martial artist", "sports", "sport", "belt"),
    "runner": ("Runner", "sports", "sport", "stopwatch"),
    "chess": ("Chess player", "sports", "smart", "chess board"),
    "chef": ("Chef", "food", "chef", "pan"),
    "baker": ("Baker", "food", "chef", "bread tray"),
    "barista": ("Barista", "food", "apron", "cup"),
    "waiter": ("Waiter", "food", "apron", "serving tray"),
    "farmer": ("Farmer", "agriculture", "overalls", "basket"),
    "gardener": ("Gardener", "agriculture", "overalls", "plant"),
    "fisherman": ("Fisherman", "agriculture", "overalls", "net"),
    "uni_student": ("University student", "students", "casual", "backpack and books"),
    "school_student": ("School student", "students", "uniform", "books"),
    "graduate": ("Graduate", "students", "smart", "graduation cap"),
    "gamer": ("Gamer", "gaming", "casual", "headset and controller"),
    "streamer": ("Streamer", "gaming", "casual", "headset"),
    "creator": ("Content creator", "gaming", "casual", "ring light"),
    "electrician": ("Electrician", "trades", "overalls", "tester"),
    "plumber": ("Plumber", "trades", "overalls", "pipe wrench"),
    "mechanic": ("Mechanic", "trades", "overalls", "spanner"),
    "carpenter": ("Carpenter", "trades", "overalls", "hammer"),
    "cleaner": ("Cleaner", "trades", "overalls", "mop"),
    "driver": ("Driver", "logistics", "smart", "steering wheel"),
    "rider": ("Delivery rider", "logistics", "casual", "parcel"),
    "warehouse": ("Warehouse worker", "logistics", "hivis", "box"),
    "hairdresser": ("Hairdresser / barber", "beauty", "apron", "scissors and comb"),
    "makeup": ("Makeup artist", "beauty", "apron", "makeup brush"),
    "spa": ("Spa therapist", "beauty", "uniform", "towel"),
    "shop_owner": ("Shop owner", "shops", "apron", "open sign"),
    "online_seller": ("Online seller", "shops", "casual", "parcel and phone"),
    "civil_servant": ("Civil servant", "public", "smart", "folder"),
    "police": ("Police", "public", "uniform", "radio"),
    "firefighter": ("Firefighter", "public", "uniform", "hose"),
    "military": ("Military", "public", "uniform", "plain cap"),
    "security": ("Security guard", "public", "uniform", "torch"),
    "scientist": ("Scientist", "science", "coat", "flask"),
    "researcher": ("Researcher", "science", "smart", "magnifying glass"),
    "tour_guide": ("Tour guide", "travel", "casual", "small flag"),
    "pilot": ("Pilot", "travel", "uniform", "model plane"),
    "cabin_crew": ("Cabin crew", "travel", "uniform", "trolley case"),
    "hotel": ("Hotel staff", "travel", "uniform", "service bell"),
    "volunteer": ("Volunteer", "community", "casual", "heart sign"),
    "charity": ("Charity worker", "community", "smart", "donation box"),
    "religious": ("Religious leader", "community", "smart", "plain book"),
    "homemaker": ("Homemaker", "home", "casual", "house model"),
    "retired": ("Retired", "home", "smart", "teacup"),
    "job_seeker": ("Job seeker", "home", "smart", "CV"),
}

# Characters that exist in 3D (alive-3d.js CHARACTERS): the launch set (plan W.2) is General, the first
# character of every group, and Tutor, Ethical hacker and Chess player. W7 adds the other 61.
BUILT = frozenset({"general"} | {next(c for c, v in CHARACTERS.items() if v[1] == g) for g in GROUPS if g != "general"}
                  | {"tutor", "hacker", "chess"})

# (job title, character, keywords: common English and Malay words)
JOBS: List[Tuple[str, str, str]] = [
    ("Manager", "manager", "pengurus, team lead, supervisor, penyelia"),
    ("General manager", "manager", "gm, pengurus besar"),
    ("Chief executive officer", "manager", "ceo, ketua pegawai eksekutif, director, pengarah"),
    ("Managing director", "manager", "md, pengarah urusan"),
    ("Operations manager", "manager", "operations, operasi"),
    ("Project manager", "manager", "pm, pengurus projek, scrum master"),
    ("Business consultant", "manager", "consultant, perunding, advisor"),
    ("Business owner", "founder", "owner, pemilik, usahawan, entrepreneur"),
    ("Founder", "founder", "co-founder, pengasas, startup"),
    ("Entrepreneur", "founder", "usahawan, business owner"),
    ("Human resources officer", "admin_hr", "hr, sumber manusia, recruiter, talent"),
    ("Recruiter", "admin_hr", "talent acquisition, headhunter, perekrut"),
    ("Administrative assistant", "admin_hr", "admin, pembantu tadbir, kerani, clerk, secretary, setiausaha"),
    ("Office manager", "admin_hr", "pengurus pejabat, office admin"),
    ("Receptionist", "admin_hr", "penyambut tetamu, front desk"),
    ("Software developer", "developer", "programmer, pengaturcara, coder, software engineer"),
    ("Web developer", "developer", "frontend, backend, full stack, pembangun web"),
    ("Mobile app developer", "developer", "android, ios, app developer, flutter"),
    ("Software engineer", "developer", "jurutera perisian, swe"),
    ("Game developer", "developer", "unity, unreal, pembangun permainan"),
    ("DevOps engineer", "developer", "devops, cloud engineer, sre"),
    ("Ethical hacker", "hacker", "white hat hacker, penetration tester, pentester"),
    ("Cyber security analyst", "hacker", "cyber security, cybersecurity, keselamatan siber, infosec, soc analyst"),
    ("Penetration tester", "hacker", "pentest, red team, white hat hacker"),
    ("Data scientist", "data_ai", "data science, sains data, machine learning"),
    ("Data analyst", "data_ai", "analyst, penganalisis data, business intelligence, bi"),
    ("AI engineer", "data_ai", "artificial intelligence, kecerdasan buatan, ml engineer"),
    ("IT support", "it_support", "helpdesk, technician, juruteknik it, sokongan it"),
    ("Network engineer", "it_support", "network, rangkaian, system administrator, sysadmin"),
    ("IT manager", "it_support", "it, teknologi maklumat"),
    ("Accountant", "accountant", "akauntan, accounting, perakaunan, cpa, acca"),
    ("Auditor", "accountant", "audit, juruaudit"),
    ("Bookkeeper", "accountant", "penyimpan kira-kira, accounts clerk"),
    ("Tax consultant", "accountant", "cukai, tax agent, perunding cukai"),
    ("Finance manager", "accountant", "kewangan, cfo, financial controller"),
    ("Banker", "banker", "bank officer, pegawai bank, banking, perbankan"),
    ("Insurance agent", "banker", "ejen insurans, takaful, insurance"),
    ("Financial planner", "banker", "financial advisor, perancang kewangan, wealth manager"),
    ("Loan officer", "banker", "pinjaman, credit officer"),
    ("Investment analyst", "banker", "pelaburan, stock broker, trader"),
    ("Lawyer", "lawyer", "peguam, advocate, solicitor, attorney, legal"),
    ("Legal adviser", "lawyer", "penasihat undang-undang, legal counsel, in-house counsel"),
    ("Paralegal", "lawyer", "legal assistant, pembantu guaman, chambering"),
    ("Judge", "judge", "hakim, magistrate, majistret"),
    ("Notary public", "notary", "notari, commissioner for oaths, pesuruhjaya sumpah"),
    ("Doctor", "doctor", "doktor, physician, medical officer, pegawai perubatan, gp"),
    ("Surgeon", "doctor", "pakar bedah, specialist, pakar"),
    ("Paediatrician", "doctor", "pediatrician, doktor kanak-kanak"),
    ("Nurse", "nurse", "jururawat, staff nurse, misi"),
    ("Midwife", "nurse", "bidan"),
    ("Caregiver", "nurse", "penjaga, carer, care worker"),
    ("Paramedic", "nurse", "medical assistant, penolong pegawai perubatan, ambulance"),
    ("Dentist", "dentist", "doktor gigi, dental surgeon, pergigian"),
    ("Pharmacist", "pharmacist", "ahli farmasi, farmasi, chemist"),
    ("Veterinarian", "vet", "vet, doktor haiwan, veterinar"),
    ("Physiotherapist", "therapist", "fisioterapi, physio"),
    ("Psychologist", "therapist", "ahli psikologi, counsellor, kaunselor, therapist"),
    ("Dietitian", "therapist", "nutritionist, pakar pemakanan"),
    ("Teacher", "teacher", "cikgu, guru, school teacher, educator, pendidik"),
    ("Kindergarten teacher", "teacher", "guru tadika, preschool teacher, tadika"),
    ("Ustaz", "teacher", "ustazah, religious teacher, guru agama"),
    ("Headmaster", "teacher", "guru besar, principal, pengetua"),
    ("Tutor", "tutor", "home tutor, tuition teacher, guru tuisyen, tuisyen"),
    ("Private tutor", "tutor", "online tutor, tuition"),
    ("Lecturer", "lecturer", "pensyarah, professor, profesor, academic"),
    ("Trainer", "trainer", "jurulatih, corporate trainer, facilitator, coach"),
    ("Life coach", "trainer", "coach, motivator, speaker, penceramah"),
    ("Engineer", "engineer", "jurutera, civil engineer, jurutera awam"),
    ("Civil engineer", "engineer", "jurutera awam, structural engineer"),
    ("Mechanical engineer", "engineer", "jurutera mekanikal"),
    ("Electrical engineer", "engineer", "jurutera elektrik"),
    ("Site supervisor", "engineer", "penyelia tapak, site engineer, construction"),
    ("Quantity surveyor", "engineer", "juruukur bahan, qs"),
    ("Contractor", "engineer", "kontraktor, builder, construction"),
    ("Architect", "architect", "arkitek, architecture, seni bina"),
    ("Draughtsman", "architect", "pelukis pelan, drafter, autocad"),
    ("Factory worker", "factory_worker", "operator, pekerja kilang, production operator"),
    ("Production supervisor", "factory_worker", "pengeluaran, manufacturing"),
    ("Technician", "factory_worker", "juruteknik, maintenance technician"),
    ("Property agent", "agent", "real estate agent, ejen hartanah, realtor, negotiator"),
    ("Property manager", "agent", "pengurus hartanah, building manager"),
    ("Interior designer", "interior", "pereka dalaman, interior design, renovation"),
    ("Salesperson", "salesperson", "jurujual, sales executive, sales rep, sales"),
    ("Sales manager", "salesperson", "pengurus jualan, business development"),
    ("Account manager", "salesperson", "key account, client manager"),
    ("Customer service", "salesperson", "khidmat pelanggan, call centre, customer support"),
    ("Marketing executive", "marketer", "pemasaran, marketing, marketer"),
    ("Digital marketer", "marketer", "digital marketing, seo, social media manager, ads"),
    ("Brand manager", "marketer", "branding, jenama"),
    ("Public relations officer", "marketer", "pr, perhubungan awam, communications"),
    ("Graphic designer", "designer", "pereka grafik, designer, graphic design"),
    ("UI/UX designer", "designer", "ui designer, ux designer, product designer, web designer"),
    ("Illustrator", "designer", "ilustrator, animator, animasi"),
    ("Artist", "artist", "pelukis, painter, seniman"),
    ("Calligrapher", "artist", "khat, kaligrafi"),
    ("Writer", "writer", "penulis, author, copywriter, content writer"),
    ("Editor", "writer", "penyunting, proofreader"),
    ("Translator", "writer", "penterjemah, interpreter, jurubahasa"),
    ("Fashion designer", "tailor", "pereka fesyen, fesyen, fashion"),
    ("Tailor", "tailor", "tukang jahit, seamstress, jahit"),
    ("Photographer", "photographer", "jurugambar, photography, fotografi, wedding photographer"),
    ("Videographer", "videographer", "jurukamera, video editor, filmmaker, editor video"),
    ("Film director", "videographer", "pengarah filem, director, producer, penerbit"),
    ("Journalist", "journalist", "wartawan, reporter, news, berita"),
    ("Presenter", "journalist", "pengacara, host, emcee, mc, news anchor, deejay radio"),
    ("Guitarist", "guitarist", "pemain gitar, musician, pemuzik, band"),
    ("Musician", "guitarist", "pemuzik, pianist, drummer, composer, komposer"),
    ("Singer", "singer", "penyanyi, vocalist, artis"),
    ("DJ", "dj", "disc jockey, music producer"),
    ("Actor", "performer", "pelakon, actress, theatre, teater"),
    ("Dancer", "performer", "penari, choreographer, koreografer"),
    ("Football player", "footballer", "footballer, soccer player, pemain bola sepak, bola"),
    ("Football coach", "footballer", "jurulatih bola sepak, soccer coach"),
    ("Futsal player", "footballer", "pemain futsal, futsal"),
    ("Cricketer", "cricketer", "cricket, pemain kriket"),
    ("Badminton player", "badminton", "pemain badminton, shuttler"),
    ("Tennis player", "badminton", "pemain tenis, squash player"),
    ("Gym coach", "gym_coach", "personal trainer, fitness trainer, jurulatih gim"),
    ("Fitness instructor", "gym_coach", "yoga teacher, aerobics, zumba, pilates"),
    ("Martial artist", "martial_artist", "silat, pesilat, karate, taekwondo, mma, boxer"),
    ("Runner", "runner", "pelari, athlete, atlet, marathon"),
    ("Swimmer", "runner", "perenang, swimming coach"),
    ("Cyclist", "runner", "penunggang basikal, cycling"),
    ("Chess player", "chess", "pemain catur, catur, chess"),
    ("Chess coach", "chess", "jurulatih catur"),
    ("Chef", "chef", "tukang masak, cook, cef, kitchen"),
    ("Cook", "chef", "tukang masak, kitchen helper"),
    ("Caterer", "chef", "katering, catering"),
    ("Baker", "baker", "pembuat roti, bakery, pastry chef, kek, cake maker"),
    ("Barista", "barista", "coffee, kopi, cafe"),
    ("Waiter", "waiter", "pelayan, waitress, server, f&b"),
    ("Restaurant owner", "waiter", "pemilik restoran, restaurant manager, kedai makan"),
    ("Food seller", "chef", "peniaga makanan, food truck, hawker, gerai"),
    ("Farmer", "farmer", "petani, peladang, agriculture, pertanian"),
    ("Planter", "farmer", "pekebun, plantation, ladang, oil palm"),
    ("Livestock farmer", "farmer", "penternak, poultry, ternakan"),
    ("Gardener", "gardener", "tukang kebun, landscaper, landskap"),
    ("Florist", "gardener", "kedai bunga, flowers, bunga"),
    ("Fisherman", "fisherman", "nelayan, fishing, aquaculture"),
    ("University student", "uni_student", "pelajar universiti, undergraduate, mahasiswa, student"),
    ("Student", "uni_student", "pelajar, college student, kolej"),
    ("Intern", "uni_student", "pelatih, internship, praktikal, latihan industri"),
    ("School student", "school_student", "murid, pelajar sekolah, secondary school"),
    ("Graduate", "graduate", "graduan, fresh graduate, convocation"),
    ("Gamer", "gamer", "esports player, pro gamer, pemain e-sukan, esports"),
    ("Streamer", "streamer", "twitch, live streamer, penstrim"),
    ("Content creator", "creator", "youtuber, tiktoker, influencer, pempengaruh, vlogger, blogger"),
    ("Electrician", "electrician", "juruelektrik, wireman, pendawai"),
    ("Plumber", "plumber", "tukang paip, paip"),
    ("Mechanic", "mechanic", "mekanik, auto technician, bengkel, workshop"),
    ("Air-cond technician", "mechanic", "aircond, juruteknik penghawa dingin, hvac"),
    ("Carpenter", "carpenter", "tukang kayu, woodworker, furniture maker"),
    ("Handyman", "carpenter", "tukang, renovation, repair, baiki"),
    ("Welder", "carpenter", "pengimpal, kimpalan"),
    ("Cleaner", "cleaner", "pembersih, cleaning, janitor, housekeeping"),
    ("Driver", "driver", "pemandu, chauffeur, Grab driver, e-hailing"),
    ("Lorry driver", "driver", "pemandu lori, truck driver, trucker"),
    ("Taxi driver", "driver", "pemandu teksi, taxi"),
    ("Bus driver", "driver", "pemandu bas"),
    ("Delivery rider", "rider", "penghantar, foodpanda, grabfood, despatch, courier, kurier"),
    ("Courier", "rider", "kurier, postman, posmen, delivery"),
    ("Warehouse worker", "warehouse", "pekerja gudang, storekeeper, stor, picker"),
    ("Logistics officer", "warehouse", "logistik, supply chain, rantaian bekalan, shipping, forwarder"),
    ("Hairdresser", "hairdresser", "pendandan rambut, hair stylist, salon"),
    ("Barber", "hairdresser", "tukang gunting, gunting rambut, barbershop"),
    ("Makeup artist", "makeup", "mua, jurusolek, solekan, bridal makeup"),
    ("Beautician", "makeup", "ahli kecantikan, nail artist, kecantikan"),
    ("Spa therapist", "spa", "massage therapist, tukang urut, urut, spa"),
    ("Shop owner", "shop_owner", "pekedai, kedai, retailer, peniaga"),
    ("Shopkeeper", "shop_owner", "penjaga kedai, cashier, juruwang"),
    ("Retail assistant", "shop_owner", "pembantu kedai, promoter"),
    ("Online seller", "online_seller", "peniaga online, shopee seller, dropshipper, reseller"),
    ("Stockist", "online_seller", "agent, ejen, distributor, pengedar"),
    ("Civil servant", "civil_servant", "penjawat awam, kakitangan kerajaan, government officer"),
    ("Administrative officer", "civil_servant", "pegawai tadbir, ptd"),
    ("Police officer", "police", "polis, police, anggota polis"),
    ("Firefighter", "firefighter", "bomba, ahli bomba, fireman"),
    ("Soldier", "military", "tentera, askar, army, navy, tentera laut, air force"),
    ("Security guard", "security", "pengawal keselamatan, guard, jaga"),
    ("Scientist", "scientist", "saintis, chemist, ahli kimia, biologist"),
    ("Lab technician", "scientist", "juruteknologi makmal, lab assistant, makmal"),
    ("Researcher", "researcher", "penyelidik, research assistant, phd, postdoc"),
    ("Tour guide", "tour_guide", "pemandu pelancong, travel guide, pelancongan"),
    ("Travel agent", "tour_guide", "ejen pelancongan, travel consultant"),
    ("Pilot", "pilot", "juruterbang, captain, first officer"),
    ("Flight attendant", "cabin_crew", "cabin crew, pramugari, pramugara, steward"),
    ("Hotel staff", "hotel", "kakitangan hotel, front office, concierge, bellboy"),
    ("Hotel manager", "hotel", "pengurus hotel, hospitality"),
    ("Event planner", "hotel", "perancang acara, wedding planner, event manager"),
    ("Volunteer", "volunteer", "sukarelawan, relawan, ngo"),
    ("Charity worker", "charity", "pekerja amal, ngo worker, social worker, pekerja sosial"),
    ("Imam", "religious", "imam, religious leader, pemimpin agama, pastor, priest"),
    ("Homemaker", "homemaker", "suri rumah, housewife, stay at home parent, house husband"),
    ("Retired", "retired", "pesara, retiree, bersara"),
    ("Job seeker", "job_seeker", "mencari kerja, unemployed, open to work, looking for job"),
    ("Optometrist", "doctor", "pakar optik, optician, kedai cermin mata"),
    ("Medical laboratory technologist", "scientist", "mlt, juruteknologi makmal perubatan"),
    ("Quality assurance", "factory_worker", "qa, qc, quality control, kawalan kualiti"),
    ("Procurement officer", "admin_hr", "purchasing, perolehan, buyer"),
    ("Secretary", "admin_hr", "setiausaha, personal assistant, pa"),
    ("Data entry clerk", "admin_hr", "kerani, data entry"),
    ("Librarian", "teacher", "pustakawan, perpustakaan, library"),
    ("Babysitter", "homemaker", "pengasuh, nanny, childcare, taska"),
    ("Freelancer", "general", "pekerja bebas, self-employed, gig worker"),
    ("Consultant", "general", "perunding, advisor, penasihat"),
]

MAX_RESULTS = 8
MISS_LENGTH = 60


def default_of(group: str) -> str:
    return next(cid for cid, c in CHARACTERS.items() if c[1] == group)


def resolve(character: str) -> str:
    """The character the 3D shows: itself when built, else its group's default, else General."""
    if character in BUILT:
        return character
    group = CHARACTERS.get(character, CHARACTERS["general"])[1]
    fallback = default_of(group)
    return fallback if fallback in BUILT else "general"


def _words(text: str) -> List[str]:
    return [w for w in re.split(r"[^a-z0-9&+]+", text.lower()) if w]


def search(query: str) -> List[Dict[str, str]]:
    """Jobs for what the owner typed, best first: [{title, character, character_name, group, group_name}]."""
    q = " ".join(_words(query or ""))
    if len(q) < 2:
        return []
    scored = []
    for i, (title, character, keywords) in enumerate(JOBS):
        t = title.lower()
        keys = [k.strip().lower() for k in keywords.split(",")]
        if q == t or q in keys:
            score = 100
        elif t.startswith(q) or any(k.startswith(q) for k in keys):
            score = 70
        elif q in t or any(q in k for k in keys):
            score = 50
        else:
            hay = set(_words(t + " " + keywords))
            words = q.split()
            hits = sum(1 for w in words if w in hay or any(h.startswith(w) for h in hay if len(w) >= 3))
            if hits < len(words):
                continue
            score = 30
        scored.append((-score, i, title, character))
    scored.sort()
    out = []
    for _, _, title, character in scored[:MAX_RESULTS]:
        name, group = CHARACTERS[character][0], CHARACTERS[character][1]
        out.append({"title": title, "character": character, "character_name": name,
                    "group": group, "group_name": GROUPS[group][0]})
    return out


def find(character: Optional[str]) -> str:
    return character if character in CHARACTERS else "general"
