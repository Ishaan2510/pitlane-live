"""
Publisher RSS feeds behind GET /api/news. Only headlines are shown: title, publisher, time and
a link to the publisher's own article; no article text, summary or image is ever kept.

Checked on 4 Dec 2026 (feed URL working, terms read):
  The Race        no RSS terms; its site terms bar reproducing articles, not linking to them.
  Autosport       "provides RSS feeds of its content as a free service to readers" (autosport.com/rss)
  Motorsport.com  "provides RSS feeds of its content as a free service to its viewers" (motorsport.com/rss)
  RaceFans        no RSS terms; its copyright notice covers reproducing articles. The feed carries
                  every series, so items are kept only when they are about F1 (see f1_only).
Dropped:
  Formula1.com    its RSS terms forbid "a webpage that simply aggregates the RSS feeds", commercial
                  use, and removing anything from an item; the feed also has no publication dates.

title_suffix strips what a publisher appends to every headline (" | Formula 1").
"""

FEEDS = [
    {'publisher': 'The Race',       'url': 'https://www.the-race.com/category/formula-1/feed/'},
    {'publisher': 'Autosport',      'url': 'https://www.autosport.com/rss/f1/news/'},
    {'publisher': 'Motorsport.com', 'url': 'https://www.motorsport.com/rss/f1/news/'},
    {'publisher': 'RaceFans',       'url': 'https://www.racefans.net/feed/',
     'f1_only': True, 'title_suffix': r'\s+\|\s+[^|]+$'},
]

# Extra names a headline may use for a team (the season.json name always matches too)
TEAM_ALIASES = {
    'Red Bull Racing': ['Red Bull'],
    'Racing Bulls':    ['VCARB'],
    'RB':              ['VCARB', 'Racing Bulls'],
    'Haas F1 Team':    ['Haas'],
    'Kick Sauber':     ['Sauber'],
}

# Category keywords, tried in this order (the first match wins; none: OTHER)
CATEGORIES = [
    ('TEAMS', r'sign(s|ed|ing)?|re-signs?|contracts?|team principal|seats?|transfers?'),
    ('TECH',  r'upgrades?|floors?|wings?|engines?|power units?|regulations?'),
    ('RACE',  r'races?|qualifying|quali|sprints?|results?|penalty|penalties|grid|grand prix|gp'),
]
