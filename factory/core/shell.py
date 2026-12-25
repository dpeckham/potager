"""The commands in a piece of shell, told apart from what is only text in it.

`tools/_policy.py` reads shell too, to refuse things. When it isn't sure it takes text for a command, and here that would count time in the wrong place.
"""
from dataclasses import dataclass, field
import re

REDIRECT = re.compile(r"&>>?|<<<|<<-?|<>|<&|>>|>\||>&|<|>")


@dataclass
class Command:
    words: list = field(default_factory=list)
    writes: bool = False  # what it prints goes to a file
    given: str = ""       # the text it is handed with <<


def commands(text):
    """Every command, also the ones in $(...), in loops and between brackets. What isn't finished, such as an open quote, goes on to the end."""
    reader = Reader(text)
    while reader.at < len(text):
        reader.read()
    return reader.found


class Reader:
    def __init__(self, text):
        self.text, self.at, self.found, self.handed = text, 0, [], []

    def until(self, mark):
        """The text up to a mark, which is passed."""
        start, end = self.at, self.text.find(mark, self.at)
        end = len(self.text) if end < 0 else end
        self.at = end + len(mark)
        return self.text[start:end]

    def read(self):
        """Up to a closing bracket, or the end."""
        text, command, word, into, quoted = self.text, Command(), None, None, False

        def end_word():
            nonlocal word, into
            if into and word is not None:
                sign, number = into
                if sign.startswith("<<") and sign != "<<<":
                    self.handed.append((command, word, sign == "<<-"))
                elif ">" in sign and number != "2" and not word.startswith(("/dev/", "$()")) and not (sign == ">&" and re.fullmatch(r"\d+-?|-", word)):
                    command.writes = True
                into = None
            elif word is not None:
                command.words.append(word)
            word = None

        def end_command():
            nonlocal command, into
            end_word()
            if command.words or command.writes:
                self.found.append(command)
            command, into = Command(), None

        while self.at < len(text):
            here, two = text[self.at], text[self.at:self.at + 2]
            self.at += 1
            if here == "\\":
                if two != "\\\n":  # which only goes on on the next line
                    word = (word or "") + two[1:]
                self.at += 1
            elif here == '"':
                quoted, word = not quoted, word or ""
            elif two == "$(" or two in ("<(", ">(") and not quoted:
                self.at += 1
                if text.startswith("$((", self.at - 2):
                    self.until("))")
                else:
                    self.read()
                word = (word or "") + "$()"
            elif here == "`":
                self.found += commands(self.until("`"))
                word = (word or "") + "$()"
            elif two == "${":
                word = (word or "") + here + self.until("}") + "}"
            elif quoted:
                word += here
            elif here == "'":
                word = (word or "") + self.until("'")
            elif here == "#" and word is None:
                self.until("\n")
                self.at -= 1
            elif here in "<>" or two == "&>":
                sign = REDIRECT.match(text, self.at - 1)[0]
                self.at += len(sign) - 1
                number, word = (word, None) if word and word.isdigit() else ("", word)
                end_word()
                into = sign, number
            elif here == "(":
                listed = word and word.endswith("=")  # X=(a b) is a list, not a command
                before = len(self.found)
                if not listed:
                    end_command()
                if text.startswith("(", self.at):
                    self.until("))")
                else:
                    self.read()
                if listed:
                    del self.found[before:]
            elif here == ")":
                end_command()
                return
            elif here in ";&|\n":
                end_command()
                if here == "\n":
                    self.hand_over()
            elif here.isspace():
                end_word()
            else:
                word = (word or "") + here
        end_command()

    def hand_over(self):
        """The lines after a command with << in it are text for that command."""
        for command, mark, indented in self.handed:
            lines = []
            while self.at < len(self.text):
                line = self.until("\n")
                if (line.lstrip("\t") if indented else line).rstrip("\r") == mark:
                    break
                lines.append(line)
            command.given = "\n".join(lines)
        self.handed = []
