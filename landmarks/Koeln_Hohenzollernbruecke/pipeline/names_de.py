"""German names for LDraw part descriptions and LEGO colours."""
GERMAN = {"Slope Brick 31  1 x  1 x  0.667": "Schräge 30° 1 x 1", "Plate": "Platte", "Brick": "Stein", "Tile": "Fliese",
          "Round": "rund", "with Groove": "", "with Hollow Stud": "mit Hohlnoppe", "with Underside Ribs": "", "Cone": "Kegel"}
CDE = {"Black": "Schwarz", "Green": "Grün", "Bright Green": "Hellgrün", "Yellow": "Gelb", "White": "Weiß", "Tan": "Beige (Tan)",
       "Orange": "Orange", "Dark Tan": "Dunkelbeige (Dark Tan)", "Reddish Brown": "Rotbraun", "Light Bluish Gray": "Hellgrau (LBG)",
       "Dark Bluish Gray": "Dunkelgrau (DBG)", "Medium Lime": "Mittel-Limette", "Very Light Bluish Gray": "Sehr hellgrau",
       "Bright Light Orange": "Hellorange", "Dark Green": "Dunkelgrün", "Pearl Gold": "Perlgold", "Dark Brown": "Dunkelbraun",
       "Dark Red": "Dunkelrot", "Olive Green": "Olivgrün", "Dark Orange": "Dunkelorange", "Sand Green": "Sandgrün",
       "Lime": "Limette", "Yellowish Green": "Gelbgrün", "Medium Nougat": "Mittel-Nougat", "Red": "Rot", "Dark Blue": "Dunkelblau", "Sand Red": "Sandrot", "Blue": "Blau",
       "Bright Pink": "Hellrosa", "Magenta": "Magenta", "Medium Azure": "Mittelazur", "Trans-Clear": "Transparent"}
def part_de(desc):
    for a, b in GERMAN.items():
        desc = desc.replace(a, b)
    return " ".join(desc.split()).replace(" x ", " × ")
def part_en(desc):
    return " ".join(desc.split()).replace(" x ", " × ")
