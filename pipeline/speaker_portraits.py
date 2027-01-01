#!/usr/bin/env python3
"""The HD pack's portraits of the people who speak, from a Portrait Scout mod.

    speaker_portraits.py --mod PS-IWD2 --game GAME --out HD/portraits

MOD is the unpacked mod of smeagolheart (setup-PS-IWD2.tp2 and portraits/), GAME
the original game. Writes OUT/<PICTURE>_T.BMP and OUT/speakers.txt, which tells
iwd2r whom each picture shows: the number of the creature's name, its dialogue
file, its animation (platform/portraits.h in the iwd2r repository). Nothing
of the game is written but those numbers and names.
"""

import argparse
import os
import re
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ie.key import Biff, bif_names, find_ci, parse_key  # noqa: E402

CRE = 0x3F1
DIALOG = 0x626  # in a CRE V2.2


class Game:
    def __init__(self, root):
        self.root = root
        with open(find_ci(root, "chitin.key"), "rb") as file:
            data = file.read()
        bifs, self.resources = parse_key(data)
        self.names = bif_names(data, bifs)
        self.bifs = {}

    def creature(self, name):
        """(name's number, dialogue, animation), or None."""
        found = self.resources.get((name.upper(), CRE))
        if found is None:
            return None
        if found.bif_index not in self.bifs:
            with open(find_ci(self.root, self.names[found.bif_index].replace("\\", "/")), "rb") as file:
                self.bifs[found.bif_index] = Biff.load(file.read())
        data = self.bifs[found.bif_index].read(found.locator)
        if data[:8] != b"CRE V2.2":
            return None
        dialog = data[DIALOG:DIALOG + 8].split(b"\0")[0].decode("ascii").upper()
        return struct.unpack_from("<I", data, 8)[0], dialog if dialog not in ("", "NONE") else "-", struct.unpack_from("<H", data, 0x28)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("mod", "game", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()

    with open(os.path.join(args.mod, "setup-PS-IWD2.tp2"), encoding="latin-1") as file:
        script = file.read()
    # The same creatures are listed for both ways of installing them.
    wanted = []
    for call in re.findall(r"LAF ps_(?:portrait|clone) [^\n]*", script):
        given = dict(re.findall(r"(\w+) = ~(\w*)~", call))
        if given.get("cre"):
            wanted.append((given["cre"], given["bmp"], given["set"]))

    game = Game(args.game)
    lines = {}
    absent = set()
    for creature, picture, folder in dict.fromkeys(wanted):
        known = game.creature(creature)
        source = find_ci(os.path.join(args.mod, "portraits", folder), picture + ".bmp")
        if known is None or source is None:
            absent.add(creature)
            continue
        lines[(picture.upper(),) + known] = source
    if not lines:
        sys.exit("speaker_portraits: nothing found")
    os.makedirs(args.out, exist_ok=True)
    for (picture, _, _, _), source in lines.items():
        shutil.copyfile(source, os.path.join(args.out, picture + "_T.BMP"))
    with open(os.path.join(args.out, "speakers.txt"), "w", encoding="ascii", newline="\n") as file:
        file.write("# picture, number of the name, dialogue file, animation\n")
        for picture, name, dialog, animation in sorted(lines):
            file.write("%s %d %s %04x\n" % (picture, name, dialog, animation))
    print("%d pictures, %d lines; not in the game: %s" % (len({line[0] for line in lines}), len(lines), " ".join(sorted(absent)) or "none"))


if __name__ == "__main__":
    main()
