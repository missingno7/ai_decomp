"""What the search needs from a project. The only thing that search/ and compile/ both know."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Result:
    score: float                                                       # 0: exact, as far as the search can see
    key: object                                                        # equal for versions with equal compiled code
    bytes: int = 0                                                     # differing bytes, for the reader only
    parts: tuple = ()                                                  # ((function, its score), ...) when a version holds several


class Problem:
    step = 60                                                          # versions that one compiler run takes comfortably

    def evaluate(self, texts):
        """{text: Result}. A version that does not compile or is refused is left out."""
        raise NotImplementedError

    def links(self):
        """{function: the functions of the version whose text decides its code}, itself and what is expanded in it. {}: not known."""
        return {}

    def settle(self, texts):
        """{text: Result} of the same versions without any shortcut that evaluate takes. The search asks for its best ones."""
        return {}

    def explain(self, texts):
        """What none of these versions reached, for whoever writes the next template. The best version comes first."""
        return ''

    def facts(self, texts):
        """{text: told() differences from the target}. Empty string: none found; absent: unchecked."""
        return {}

    def blame(self, text):
        """{line of this version, from 0: how much of the difference its code shows}. {}: not known."""
        return {}

    def expect(self, text):
        """{function: {kind of choice: log odds that such a choice repairs the difference}}, and under 'line' what a blamed line adds. A guess for
        the order of the search, never part of a score. {}: not known."""
        return {}

    def clues(self, text):
        """[(start, end, {'call', 'global', 'number': what only the original has}, header, source file)] of each body in this version
        that may change, from its first { on. []: not known, so only the template is searched."""
        return []

    def refusal(self, text):
        """Why evaluate left this version out, for the reader."""
        return ''

    def confirm(self, text):
        """None when the version holds in the real source file with every neighbour unchanged, else the reason."""
        raise NotImplementedError
