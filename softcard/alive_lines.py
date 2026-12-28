"""What the alive profile's character says (plan W.6). No AI: a fixed bank of lines.

Every moment has 8-10 wordings. The page picks one at random and never the same one twice in a row.
{name}, {first}, {title} and {company} are filled in here from the owner's details, and a line that
needs a detail the owner left empty is left out. {greet} is filled in on the page from the visitor's
clock ("Good morning", "Good afternoon", "Good evening").
"""

import re
from typing import Dict, List

LINES: Dict[str, List[str]] = {
    "greet": [
        "{greet}! I'm {name}. This is my profile. Would you like to know more about me?",
        "Hi, I'm {name}. Thanks for stopping by! What would you like to know?",
        "{greet}! I'm {name}, {title}. Have a look around.",
        "Hello! I'm {name}. Nice to meet you. Where shall we start?",
        "{greet}, and welcome! I'm {name}. Pick anything below and I'll show you.",
        "Hi there! {name} here. I work at {company}. Want to know more?",
        "Hello, I'm {name}. I'm glad you scanned my code! What can I show you?",
        "{greet}! I'm {name}. Ask me anything from the menu.",
    ],
    "back": [
        "Welcome back! Good to see you again. What would you like to see this time?",
        "Oh, hello again! I'm {name}. Anything else you'd like to know?",
        "You're back! Pick anything you'd like to see.",
        "{greet}, and welcome back! Where shall we go this time?",
        "Nice to see you again! Have a look around.",
        "Hello again! I'm still here. What can I show you?",
        "Welcome back. Need my contact details again?",
        "Hi again! Pick something from the menu.",
    ],
    "menu": [
        "What else would you like to know?",
        "Anything else? Pick from the menu.",
        "Where to next?",
        "Shall I show you something else?",
        "What would you like to see now?",
        "Is there anything else you'd like to know about me?",
        "Pick another one, I'm happy to show you.",
        "What's next?",
    ],
    "nudge": [
        "Take your time. Tap anything in the menu and I'll show you.",
        "Not sure where to start? Try About me.",
        "I'm still here! Pick anything you like.",
        "You can save my contact any time with Save contact.",
        "Psst! The menu is right there.",
        "In a hurry? Plain view shows everything at once.",
        "Want to get in touch? Try Contact.",
        "Have a look at my skills, if you like.",
    ],
    "saved": [
        "Thanks for saving my contact! Talk soon.",
        "Great, now you have my number. Feel free to get in touch.",
        "Saved! I look forward to hearing from you.",
        "Thank you! You can reach me any time.",
        "Done! Now we're connected.",
        "Thanks! Don't be a stranger.",
        "Lovely, thank you. Say hello any time.",
        "Got it! My details are in your contacts now.",
    ],
    "photo": [
        "This is me!",
        "Here's what I look like in real life.",
        "That's me. Nice to meet you properly!",
        "Here I am. Now you'll recognise me.",
        "A photo of me, so you know who you're talking to.",
        "That's the real me.",
        "Here's my photo. Say hi if you see me!",
        "Yes, this is me!",
    ],
    "about": [
        "Here's a little about me.",
        "Let me tell you about myself.",
        "A few words about who I am.",
        "This is my story, in short.",
        "Here's what I'm all about.",
        "Want to know me better? Read this.",
        "Here's a bit about me and what I do.",
        "Let me introduce myself properly.",
    ],
    "contact": [
        "Here's how to reach me. Save my contact so you have it.",
        "Here are my details. Call, message or email, whatever suits you.",
        "Want to get in touch? Here's my card.",
        "This is how you can reach me.",
        "Here's my contact card. Tap Save contact to keep it.",
        "Get in touch any time. Here's how.",
        "My details are here. I usually reply quickly.",
        "Here you go, all the ways to reach me.",
    ],
    "work": [
        "I'm {title} at {company}.",
        "This is what I do.",
        "Here's where I work and what I do.",
        "I work as {title}.",
        "Right now I'm with {company}.",
        "My work, in a nutshell.",
        "This is my job. I enjoy it!",
        "Here's my current role.",
    ],
    "experience": [
        "Here's where I've worked.",
        "My experience so far.",
        "These are the places I've worked.",
        "Here's my work history.",
        "A look at what I've done before.",
        "This is the road that brought me here.",
        "My experience, step by step.",
        "Here's what I've been up to over the years.",
    ],
    "education": [
        "Here's where I studied.",
        "My education.",
        "This is where I learned what I know.",
        "Here are my studies.",
        "My school and studies.",
        "Where I studied, and what.",
        "Here's my education, in short.",
        "This is my learning so far.",
    ],
    "skills": [
        "These are the things I'm good at.",
        "Here are my skills.",
        "What I can do for you.",
        "My strengths, in a few words.",
        "Here's what I bring to the table.",
        "These are my skills. Ask me about any of them.",
        "Here's what I do best.",
        "A few things I'm good at.",
    ],
    "projects": [
        "Here are some things I've worked on.",
        "My projects.",
        "A few projects I'm proud of.",
        "Here's some of my work.",
        "Take a look at what I've made.",
        "These are my projects.",
        "Some of the work I've done.",
        "Here's what I've been building.",
    ],
    "certifications": [
        "Here are my certificates.",
        "My certifications.",
        "These are the certificates I've earned.",
        "Here's proof I know my stuff!",
        "A few certificates I've worked for.",
        "My qualifications.",
        "These are my certificates.",
        "Here are the courses I've completed.",
    ],
    "languages": [
        "These are the languages I speak.",
        "Here are my languages.",
        "I can talk to you in any of these.",
        "The languages I speak.",
        "Pick a language, I'll do my best!",
        "Here's how many languages I speak.",
        "My languages.",
        "We can talk in any of these.",
    ],
    "links": [
        "Find me online here.",
        "Here's where you can find me on the web.",
        "My website and social networks.",
        "Follow me here.",
        "Here are my links.",
        "You can also find me here.",
        "More of me, online.",
        "Here's where I am on the internet.",
    ],
}

_TOKEN = re.compile(r"\{(\w+)\}")


def filled(details: Dict[str, str]) -> Dict[str, List[str]]:
    """The lines with the owner's details filled in. {greet} is kept for the page."""
    values = {
        "name": details.get("name") or "",
        "first": (details.get("name") or "").split(" ")[0],
        "title": details.get("title") or "",
        "company": details.get("company") or "",
    }
    out: Dict[str, List[str]] = {}
    for moment, lines in LINES.items():
        kept = []
        for line in lines:
            tokens = [t for t in _TOKEN.findall(line) if t != "greet"]
            if all(values.get(t) for t in tokens):
                kept.append(_TOKEN.sub(lambda m: m.group(0) if m.group(1) == "greet" else values[m.group(1)], line))
        out[moment] = kept
    return out
