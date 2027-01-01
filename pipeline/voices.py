#!/usr/bin/env python3
"""The HD pack's voices from smeagolheart's mod S9-IWD2Voices.

    python3 -I pipeline/voices.py MOD_FOLDER OUT --tlk GAME/dialog.tlk [--tlk ...]

MOD_FOLDER is the unpacked mod (Data/, TRA/, WAV/). OUT, a new folder, gets the
sounds and voices.txt: who says which line, as the game reads it
(platform/voices.h in thierbig/iwd2r). No text of the game goes in there, only
a hash of it. Each --tlk is looked through to say how many lines it has."""

import argparse
import os
import re
import shutil
import struct
import sys

LISTS = ("core", "common", "minor")


def fail(text):
    sys.exit("voices: " + text)


def read(path):
    with open(path, "rb") as file:
        return file.read()


def fnv(data):
    value = 0xCBF29CE484222325
    for byte in data:
        value = (value ^ byte) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return value


def texts_of(path):
    # Five of them around a text that has one itself.
    found = re.findall(rb"@(\d+)\s*=\s*(?:~~~~~(.*?)~~~~~|~([^~]*)~)", read(path), re.S)
    return {int(number): long or short for number, long, short in found}


def lines_of(tlk):
    data = read(tlk)
    if data[:8] != b"TLK V1  ":
        fail("%s isn't a dialog.tlk" % tlk)
    count, start = struct.unpack_from("<II", data, 10)
    lines = []
    for i in range(count):
        flags, offset, size = struct.unpack_from("<H16xII", data, 18 + 26 * i)
        lines.append(data[start + offset:start + offset + size] if flags & 1 else b"")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mod")
    parser.add_argument("out")
    parser.add_argument("--tlk", action="append", default=[])
    args = parser.parse_args()
    if os.path.exists(args.out):
        fail("%s is there already" % args.out)
    wav = os.path.join(args.mod, "WAV")
    sounds = {os.path.splitext(name)[0].upper(): name for name in os.listdir(wav)}

    # Dialogue files of one person: all of them have the voice.
    people = {}
    for line in read(os.path.join(args.mod, "Data", "speakers.txt")).decode("ascii").splitlines():
        words = line.split()
        if len(words) == 2:
            people.setdefault(words[1], []).append(words[0].upper())
    files_of = {name: names for names in people.values() for name in names}

    lines = []  # dialogue file, text, sound
    for which in LISTS:
        text_of = texts_of(os.path.join(args.mod, "TRA", "english", "text_%s.tra" % which))
        for line in read(os.path.join(args.mod, "Data", "mapping_%s.txt" % which)).decode("ascii").splitlines():
            if not line.strip():
                continue
            _, sound, number, dialog, _ = line.upper().split()
            text = text_of.get(int(number))
            if not text or sound not in sounds or dialog == "-":
                print("left out: %s, by %s" % (sound, dialog))
                continue
            lines.append((dialog, text, sound))

    voices = {(dialog, fnv(text)): sound for dialog, text, sound in reversed(lines)}
    # The person's other files have it too, but for what they say in their own way.
    for dialog, text, sound in lines:
        for name in files_of.get(dialog, []):
            voices.setdefault((name, fnv(text)), sound)

    os.makedirs(args.out)
    kept = set(voices.values())
    with open(os.path.join(args.out, "voices.txt"), "w", encoding="ascii", newline="\n") as file:
        file.write("# AI-generated voices by smeagolheart, for lines the game leaves silent.\n")
        file.write("# Made with Breeze TTS 2 by BreezeBlue, under its Research and Non-Commercial\n")
        file.write("# License, which covers the sounds too: not for sale, not for training other\n")
        file.write("# models, not for imitating a real person or misleading anyone.\n")
        file.write("# https://huggingface.co/BreezeBlue/Breeze-TTS-2\n")
        file.write("# A dialogue file, its line (FNV-1a of the text), the sound.\n")
        for (dialog, text), sound in sorted(voices.items()):
            file.write("%s %016x %s\n" % (dialog, text, sound))
    for sound in sorted(kept):
        shutil.copyfile(os.path.join(wav, sounds[sound]), os.path.join(args.out, sound + ".wav"))
    print("%d sounds for %d lines of %d dialogue files; %d sounds not needed" % (len(kept), len(voices), len({name for name, _ in voices}), len(sounds) - len(kept)))
    for tlk in args.tlk:
        there = set(lines_of(tlk))
        print("%s: %d of %d texts are in it" % (tlk, sum(text in there for _, text, _ in lines), len(lines)))


if __name__ == "__main__":
    main()
